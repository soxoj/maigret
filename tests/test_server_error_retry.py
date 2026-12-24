"""A 5xx answer is transient: `--retries` has to give the site a second try.

TROUBLESHOOTING.md tells users to rerun a suspicious run with `--retries 2`
because "transient 5xx / timeouts often clear on a second try", and
`errors.is_permanent` is the predicate that decides which failed sites are
included in that rerun (checking.get_failed_sites). 429 — the branch 15 lines
above the 5xx branch in error_detection.detect_error_page — is in the
retryable list; the 5xx class was not, so the documented rerun never included
a site that answered 5xx and the site stayed UNKNOWN in the final report.
"""

import logging
from unittest.mock import Mock

import pytest
from werkzeug.wrappers import Response

from maigret import checking, errors
from maigret.result import MaigretCheckStatus
from maigret.sites import MaigretSite


def test_server_errors_are_retryable():
    assert not errors.is_permanent("Server")
    # The 429 sibling from the same function stays retryable as well.
    assert not errors.is_permanent("Rate limited")


@pytest.mark.asyncio
async def test_retries_recheck_a_site_that_answers_503_then_200(httpserver):
    responses = []

    def handler(request):
        responses.append(request.path)
        if len(responses) == 1:
            return Response("<html>maintenance</html>", status=503)
        return Response("<html>profile</html>", status=200)

    httpserver.expect_request("/alice").respond_with_handler(handler)
    base = httpserver.url_for("/")
    site = MaigretSite(
        "Local",
        {
            "urlMain": base,
            "url": base + "{username}",
            "checkType": "status_code",
        },
    )

    results = await checking.maigret(
        "alice",
        {"Local": site},
        logging.getLogger(__name__),
        query_notify=Mock(),
        timeout=5,
        retries=2,
        no_progressbar=True,
        dns_resolver="threaded",
    )

    assert len(responses) == 2
    assert results["Local"]["status"].status == MaigretCheckStatus.CLAIMED
