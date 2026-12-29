"""The terminal says why a site was skipped, not that the username was bad.

Every ILLEGAL result used to print "Illegal Username Format For This Site!".
Four different things end as ILLEGAL and only one of them is about the
username. A run by email, phone or vk_id lands most entries in the other
three, so the terminal blamed the name for thousands of sites that were
simply not applicable, and a user reading the output has no way to tell a
site that refused the name from a site that was never asked.
"""

from maigret.errors import CheckError
from maigret.notify import QueryNotifyPrint
from maigret.result import MaigretCheckResult, MaigretCheckStatus


def _illegal(error=None, site="TEST_SITE"):
    return MaigretCheckResult(
        username="test",
        status=MaigretCheckStatus.ILLEGAL,
        site_name=site,
        site_url_user="http://example.com/test",
        error=error,
    )


def _line(result):
    return QueryNotifyPrint(color=False).update(result)


def test_a_disabled_entry_does_not_blame_the_username():
    assert (
        _line(_illegal(CheckError("Check is disabled")))
        == "[-] TEST_SITE: Search is disabled for this site"
    )


def test_an_identifier_type_mismatch_says_so():
    assert (
        _line(_illegal(CheckError("Unsupported identifier type", 'Want "email"')))
        == "[-] TEST_SITE: Not checked: this site takes another identifier type"
    )


def test_a_missing_gateway_reports_the_reason():
    assert (
        _line(_illegal(CheckError("Skipped", "no i2p gateway configured")))
        == "[-] TEST_SITE: Not checked: no i2p gateway configured"
    )


def test_a_rejected_username_keeps_the_original_wording():
    assert (
        _line(_illegal(CheckError("Unsupported username format", 'Want "^[a-z]+$"')))
        == "[-] TEST_SITE: Illegal Username Format For This Site!"
    )


def test_a_result_without_an_error_keeps_the_original_wording():
    assert _line(_illegal()) == "[-] TEST_SITE: Illegal Username Format For This Site!"


def test_an_unexpected_illegal_reason_is_shown_verbatim():
    assert (
        _line(_illegal(CheckError("Proxy", "bad credentials")))
        == "[-] TEST_SITE: Not checked: Proxy error: bad credentials"
    )
