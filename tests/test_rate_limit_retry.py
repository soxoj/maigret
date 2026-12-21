"""A rate-limited check must not read as a missing account.

Sites behind a strict limiter answer the first request with 429 and the real
page a moment later. Before this change that first answer became the site's
result: the account was reported as an error instead of found. One bounded
re-ask fixes it, and a limiter that asks for a long wait is honoured as a no
rather than stalling the scan.
"""

import logging
import time
from unittest.mock import Mock

import pytest
from werkzeug import Response

from maigret.checking import (
    RATE_LIMIT_MAX_WAIT,
    RATE_LIMIT_RETRIES,
    SimpleAiohttpChecker,
    maigret as maigret_scan,
    rate_limit_wait,
)
from maigret.result import MaigretCheckStatus
from maigret.sites import MaigretSite


def make_checker(url, timeout=5):
    checker = SimpleAiohttpChecker(logger=logging.getLogger(__name__), proxy=None)
    checker.prepare(url, headers={}, timeout=timeout)
    return checker


def requests_seen(httpserver):
    return [request.path for request, _ in httpserver.log]


@pytest.mark.asyncio
async def test_a_rate_limited_request_is_retried_once(httpserver):
    seen = []

    def limiter(request):
        seen.append(request.path)
        if len(seen) == 1:
            return Response("slow down", status=429, headers={"Retry-After": "0"})
        return Response("profile-card", status=200)

    httpserver.expect_request("/alice").respond_with_handler(limiter)

    html, status, error = await make_checker(httpserver.url_for("/alice")).check()

    assert error is None
    assert status == 200
    assert "profile-card" in html
    assert requests_seen(httpserver) == ["/alice", "/alice"]


@pytest.mark.asyncio
async def test_a_site_that_always_rate_limits_is_asked_twice_not_forever(httpserver):
    httpserver.expect_request("/alice").respond_with_data(
        "slow down", status=429, headers={"Retry-After": "0"}
    )

    _, status, _ = await make_checker(httpserver.url_for("/alice")).check()

    assert status == 429
    assert len(requests_seen(httpserver)) == RATE_LIMIT_RETRIES + 1


@pytest.mark.asyncio
async def test_a_long_retry_after_is_not_waited_out(httpserver):
    httpserver.expect_request("/alice").respond_with_data(
        "come back later", status=429, headers={"Retry-After": str(RATE_LIMIT_MAX_WAIT + 1)}
    )

    started = time.monotonic()
    _, status, _ = await make_checker(httpserver.url_for("/alice")).check()
    elapsed = time.monotonic() - started

    assert status == 429
    assert requests_seen(httpserver) == ["/alice"]
    assert elapsed < 2


@pytest.mark.asyncio
async def test_a_bare_503_is_not_retried(httpserver):
    httpserver.expect_request("/alice").respond_with_data("down", status=503)

    _, status, _ = await make_checker(httpserver.url_for("/alice")).check()

    assert status == 503
    assert requests_seen(httpserver) == ["/alice"]


@pytest.mark.asyncio
async def test_a_503_that_names_a_wait_is_retried(httpserver):
    seen = []

    def busy(request):
        seen.append(request.path)
        if len(seen) == 1:
            return Response("busy", status=503, headers={"Retry-After": "0"})
        return Response("profile-card", status=200)

    httpserver.expect_request("/alice").respond_with_handler(busy)

    _, status, error = await make_checker(httpserver.url_for("/alice")).check()

    assert error is None
    assert status == 200
    assert requests_seen(httpserver) == ["/alice", "/alice"]


def test_rate_limit_wait_covers_the_forms_sites_send():
    assert rate_limit_wait(200, {}) is None
    assert rate_limit_wait(429, None) == 1.0
    assert rate_limit_wait(429, {"Retry-After": "3"}) == 3.0
    assert rate_limit_wait(429, {"Retry-After": "0"}) == 0.0
    # the HTTP-date form is not turned into a delay here; a 429 still gets the
    # short default, a 503 is left alone
    assert rate_limit_wait(429, {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}) == 1.0
    assert rate_limit_wait(503, {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}) is None
    assert rate_limit_wait(429, {"Retry-After": "120"}) is None
    assert rate_limit_wait(503, {}) is None


@pytest.mark.slow
@pytest.mark.asyncio
async def test_a_rate_limited_site_still_reports_the_account_as_claimed(httpserver):
    seen = []

    def limiter(request):
        seen.append(request.path)
        if len(seen) == 1:
            return Response("slow down", status=429, headers={"Retry-After": "0"})
        return Response("profile-card", status=200)

    httpserver.expect_request("/alice").respond_with_handler(limiter)
    site = MaigretSite(
        "Limited",
        {
            "urlMain": httpserver.url_for("/"),
            "url": httpserver.url_for("/{username}"),
            "checkType": "status_code",
        },
    )

    results = await maigret_scan(
        "alice",
        {site.name: site},
        logging.getLogger(__name__),
        query_notify=Mock(),
        timeout=5,
        no_progressbar=True,
    )

    status = results["Limited"]["status"]
    assert status.status == MaigretCheckStatus.CLAIMED, status
