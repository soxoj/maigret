"""--retries has to re-ask the sites most likely to answer the second time.

A 5xx is the site's own trouble and clears on its own, but it was classified
as a permanent error, so get_failed_sites() never handed it back to the retry
loop: --retries silently skipped exactly the failures a retry is for.
"""

import logging
from unittest.mock import Mock

from maigret import checking

import pytest
from werkzeug import Response

from maigret.checking import maigret as maigret_scan
from maigret.errors import is_permanent
from maigret.result import MaigretCheckStatus
from maigret.sites import MaigretSite


@pytest.fixture
def pauses(monkeypatch):
    """Record the wait before each retry pass instead of sitting it out."""
    recorded = []

    async def fake_pause(delay):
        recorded.append(delay)

    monkeypatch.setattr(checking, '_retry_pause', fake_pause)
    return recorded


def make_site(httpserver):
    return MaigretSite(
        'Loopback',
        {
            'url': httpserver.url_for('/{username}'),
            'urlMain': httpserver.url_for('/'),
            'checkType': 'status_code',
        },
    )


async def scan(httpserver, retries):
    site = make_site(httpserver)
    results = await maigret_scan(
        'alice',
        {site.name: site},
        logging.getLogger(__name__),
        query_notify=Mock(),
        timeout=5,
        no_progressbar=True,
        retries=retries,
    )
    return results['Loopback']['status']


def requests_seen(httpserver):
    return [request.path for request, _ in httpserver.log]


@pytest.mark.asyncio
async def test_a_server_error_is_retried_when_retries_are_allowed(httpserver, pauses):
    seen = []

    def flaky(request):
        seen.append(request.path)
        if len(seen) == 1:
            return Response('boom', status=500)
        return Response('profile-card', status=200)

    httpserver.expect_request('/alice').respond_with_handler(flaky)

    status = await scan(httpserver, retries=1)

    assert status.status == MaigretCheckStatus.CLAIMED, status
    assert status.error is None
    assert requests_seen(httpserver) == ['/alice', '/alice']


@pytest.mark.asyncio
async def test_a_server_error_is_not_retried_without_retries(httpserver, pauses):
    httpserver.expect_request('/alice').respond_with_data('boom', status=500)

    status = await scan(httpserver, retries=0)

    assert status.status == MaigretCheckStatus.UNKNOWN
    assert status.error is not None
    assert requests_seen(httpserver) == ['/alice']


@pytest.mark.asyncio
async def test_a_site_that_keeps_failing_stops_at_the_retry_budget(httpserver, pauses):
    httpserver.expect_request('/alice').respond_with_data('boom', status=500)

    status = await scan(httpserver, retries=2)

    assert status.status == MaigretCheckStatus.UNKNOWN
    assert len(requests_seen(httpserver)) == 3


@pytest.mark.asyncio
async def test_a_missing_account_is_never_retried(httpserver, pauses):
    # a 404 is an answer, not a failure: the site already told us what we asked
    httpserver.expect_request('/alice').respond_with_data('not found', status=404)

    status = await scan(httpserver, retries=2)

    assert status.status == MaigretCheckStatus.AVAILABLE
    assert requests_seen(httpserver) == ['/alice']


@pytest.mark.asyncio
async def test_the_wait_between_passes_grows_and_is_capped(httpserver, pauses):
    httpserver.expect_request('/alice').respond_with_data('boom', status=500)

    await scan(httpserver, retries=3)

    # first pass waits the base delay, each further pass doubles it, and the
    # cap keeps a long retry budget from stalling the scan
    assert pauses == [2.0, 4.0, 8.0]


def test_server_errors_are_temporary_and_refusals_are_not():
    assert is_permanent('Server') is False
    assert is_permanent('Server disconnected') is False
    # a refusal or a broken response is not going to clear by asking again
    assert is_permanent('Access denied') is True
    assert is_permanent('Captcha') is True
    assert is_permanent('SSL') is True
