"""checkType response_url is documented as a final-URL check, but the verdict
never looks at the URL.

CONTRIBUTING.md tells site editors that response_url "follows the redirect
chain and inspects the final URL", and that it is the right mode when a site
"reliably redirects missing-user URLs to a different path ... while
existing-user URLs stay put".

checking.py does something else: for response_url it turns redirects off
("capture the http status from the original URL request") and the verdict is
`200 <= status_code < 300 and is_presense_detected`.  The Location of a 3xx
is never compared with the requested URL.

The cost shows up on the sites this mode exists for.  A site that starts
canonicalising its profile URLs (a locale prefix, a trailing slash, a
lower-cased name) answers 302 for a real account, so the entry reports
AVAILABLE for every username and the site silently stops reporting anyone.
The redirect target is right there in the response and says which case it is.
"""

import logging
from unittest.mock import Mock

import pytest
from werkzeug.wrappers import Response

from maigret import checking
from maigret.result import MaigretCheckStatus
from maigret.sites import MaigretSite


def _response_url_site(base):
    return MaigretSite(
        "Local",
        {
            "urlMain": base,
            "url": base + "u/{username}",
            "checkType": "response_url",
        },
    )


async def _check(site, username):
    return await checking.maigret(
        username,
        {"Local": site},
        logging.getLogger(__name__),
        query_notify=Mock(),
        timeout=5,
        no_progressbar=True,
        dns_resolver="threaded",
    )


@pytest.mark.asyncio
async def test_a_canonicalising_redirect_still_reads_as_claimed(httpserver):
    """A real profile that redirects to its canonical URL is a hit.

    /u/alice answers 302 -> /en/u/alice (200, the profile page); a name that
    does not exist answers 302 -> /error.  Both are 3xx, so the current
    status-only verdict reports AVAILABLE for both and the site stops
    reporting anyone.  The username in the redirect target is the signal.
    """

    httpserver.expect_request("/u/alice").respond_with_data(
        "", status=302, headers={"Location": "/en/u/alice"}
    )
    httpserver.expect_request("/en/u/alice").respond_with_data(
        "<html><title>alice</title></html>", status=200
    )
    httpserver.expect_request("/u/noonewouldeverusethis7").respond_with_data(
        "", status=302, headers={"Location": "/error"}
    )
    httpserver.expect_request("/error").respond_with_data(
        "<html><title>not found</title></html>", status=200
    )

    base = httpserver.url_for("/")
    results = await _check(_response_url_site(base), "alice")

    assert results["Local"]["status"].status == MaigretCheckStatus.CLAIMED


@pytest.mark.asyncio
async def test_a_redirect_away_from_the_profile_still_reads_as_available(httpserver):
    """The other half of the same rule: a redirect to /login is not a hit."""

    httpserver.expect_request("/u/alice").respond_with_data(
        "", status=302, headers={"Location": "/login"}
    )
    httpserver.expect_request("/login").respond_with_data(
        "<html><title>sign in</title></html>", status=200
    )

    base = httpserver.url_for("/")
    results = await _check(_response_url_site(base), "alice")

    assert results["Local"]["status"].status == MaigretCheckStatus.AVAILABLE


@pytest.mark.asyncio
async def test_a_profile_served_in_place_is_unchanged(httpserver):
    """No redirect, 200 at the profile URL: the existing behaviour."""

    httpserver.expect_request("/u/alice").respond_with_data(
        "<html><title>alice</title></html>", status=200
    )

    base = httpserver.url_for("/")
    results = await _check(_response_url_site(base), "alice")

    assert results["Local"]["status"].status == MaigretCheckStatus.CLAIMED


@pytest.mark.asyncio
async def test_a_redirect_to_a_search_page_is_not_the_account(httpserver):
    """The name in a query string is not a profile: /u/x -> /search?q=x."""

    httpserver.expect_request("/u/alice").respond_with_data(
        "", status=302, headers={"Location": "/search?q=alice"}
    )
    httpserver.expect_request("/search?q=alice").respond_with_data(
        "<html><title>search</title></html>", status=200
    )

    base = httpserver.url_for("/")
    results = await _check(_response_url_site(base), "alice")

    assert results["Local"]["status"].status == MaigretCheckStatus.AVAILABLE


@pytest.mark.asyncio
async def test_both_names_redirected_to_the_same_place_stay_distinguishable(httpserver):
    """A site that bounces everyone to /login reports nobody, not everybody."""

    httpserver.expect_request("/u/alice").respond_with_data(
        "", status=302, headers={"Location": "/login"}
    )
    httpserver.expect_request("/u/noonewouldeverusethis7").respond_with_data(
        "", status=302, headers={"Location": "/login"}
    )
    httpserver.expect_request("/login").respond_with_data(
        "<html><title>sign in</title></html>", status=200
    )

    base = httpserver.url_for("/")
    site = _response_url_site(base)

    claimed = await _check(site, "alice")
    missing = await _check(_response_url_site(base), "noonewouldeverusethis7")

    assert claimed["Local"]["status"].status == MaigretCheckStatus.AVAILABLE
    assert missing["Local"]["status"].status == MaigretCheckStatus.AVAILABLE


@pytest.mark.asyncio
async def test_a_redirect_hit_carries_medium_confidence(httpserver):
    """The site addressed the account, so this is not a bare status code.

    A redirect that still carries the username is the site's own statement
    that the account exists, the same weight as a profile marker. Before, the
    3xx fell through the "2xx only" branch of the confidence scale and every
    such hit was reported as low confidence.
    """

    httpserver.expect_request("/u/alice").respond_with_data(
        "", status=301, headers={"Location": "/en/u/alice"}
    )
    httpserver.expect_request("/en/u/alice").respond_with_data(
        "<html><title>alice</title></html>", status=200
    )

    base = httpserver.url_for("/")
    results = await _check(_response_url_site(base), "alice")
    status = results["Local"]["status"]

    assert status.status == MaigretCheckStatus.CLAIMED
    assert status.confidence == "medium"


@pytest.mark.asyncio
async def test_a_plain_200_hit_keeps_its_own_confidence(httpserver):
    """Guard for the other direction: no redirect, no upgrade.

    A page that does not name the user and has no marker is low confidence,
    and the redirect branch must not lift it.
    """

    httpserver.expect_request("/u/alice").respond_with_data(
        "<html><title>profile</title></html>", status=200
    )

    base = httpserver.url_for("/")
    results = await _check(_response_url_site(base), "alice")
    status = results["Local"]["status"]

    assert status.status == MaigretCheckStatus.CLAIMED
    assert status.confidence == "low"
