"""detect_error_page status-code classification."""

from maigret.error_detection import detect_error_page


def test_fail_flag_match_wins_over_everything():
    err = detect_error_page("this page has a cUSTOM marker", 200, fail_flags={"cUSTOM marker": "custom msg"})
    assert err is not None
    assert "custom msg" in str(err)


def test_403_reports_access_denied_with_proxy_hint():
    err = detect_error_page("", 403)
    assert err is not None
    assert "403" in str(err)


def test_403_can_be_ignored():
    assert detect_error_page("", 403, ignore_403=True) is None


def test_401_reports_login_required():
    err = detect_error_page("", 401)
    assert err is not None
    assert "401" in str(err)


def test_429_reports_rate_limited():
    err = detect_error_page("", 429)
    assert err is not None
    assert "429" in str(err)


def test_999_is_reported_not_treated_as_available():
    err = detect_error_page("", 999)
    assert err is not None


def test_plain_200_is_no_error():
    assert detect_error_page("<html>profile of bob</html>", 200) is None


def test_fail_flags_need_html():
    # No body: substring markers have nothing to match against.
    assert detect_error_page("", 200, fail_flags={"marker": "msg"}) is None
