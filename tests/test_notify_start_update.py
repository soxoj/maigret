"""QueryNotifyPrint start/finish, colored formatting, and update() branches."""

import pytest
from colorama import Fore

from maigret.notify import QueryNotifyPrint
from maigret.result import (
    KeywordMatchStatus,
    MaigretCheckResult,
    MaigretCheckStatus,
)


def _claimed(**kw):
    base = dict(
        username="test",
        status=MaigretCheckStatus.CLAIMED,
        site_name="TEST_SITE",
        site_url_user="http://example.com/test",
    )
    base.update(kw)
    return MaigretCheckResult(**base)


class TestStart:
    def test_start_no_color_prints_plain_title(self, capsys):
        QueryNotifyPrint(color=False).start("someuser")
        out = capsys.readouterr().out
        assert "[*] Checking username someuser on:" in out
        assert "\x1b[" not in out

    def test_start_color_prints_ansi_title(self, monkeypatch):
        import maigret.notify as notify_module

        printed = []
        monkeypatch.setattr(notify_module, "_print_encodable", printed.append)
        QueryNotifyPrint(color=True).start("someuser")
        out = printed[0]
        assert "Checking username" in out
        assert "someuser" in out
        assert "\x1b[" in out

    def test_start_honors_custom_id_type(self, capsys):
        QueryNotifyPrint(color=False).start("someone", id_type="gaia_id")
        assert "[*] Checking gaia_id someone on:" in capsys.readouterr().out

    def test_start_silent_prints_nothing(self, capsys):
        QueryNotifyPrint(color=False, silent=True).start("someuser")
        assert capsys.readouterr().out == ""

    def test_finish_is_a_quiet_noop(self, capsys):
        assert QueryNotifyPrint(color=False).finish() is None
        assert capsys.readouterr().out == ""


class TestColoredFormatting:
    def test_colored_notify_wraps_status_and_text(self):
        n = QueryNotifyPrint(color=True)
        line = n.make_colored_terminal_notify("+", "SITE", Fore.GREEN, Fore.GREEN, "appendix")
        assert "SITE" in line
        assert "+" in line
        assert "appendix" in line
        assert Fore.GREEN in line

    def test_make_terminal_notify_delegates_by_color_flag(self):
        colored = QueryNotifyPrint(color=True).make_terminal_notify(
            "+", "SITE", Fore.GREEN, Fore.GREEN, "x"
        )
        plain = QueryNotifyPrint(color=False).make_terminal_notify(
            "+", "SITE", Fore.GREEN, Fore.GREEN, "x"
        )
        assert Fore.GREEN in colored
        assert plain == "[+] SITE: x"


class TestUpdateBranches:
    def test_keyword_match_uses_double_plus(self):
        n = QueryNotifyPrint(color=False)
        result = _claimed(
            keyword_match_status=KeywordMatchStatus.KEYWORD_FOUND,
            keywords=["music"],
        )
        assert n.update(result).startswith("[++] TEST_SITE")

    def test_similar_claimed_uses_question_mark(self):
        n = QueryNotifyPrint(color=False)
        assert n.update(_claimed(), is_similar=True).startswith("[?] TEST_SITE")

    def test_found_only_hides_available(self):
        n = QueryNotifyPrint(color=False, print_found_only=True)
        result = MaigretCheckResult(
            username="test",
            status=MaigretCheckStatus.AVAILABLE,
            site_name="TEST_SITE",
            site_url_user="http://example.com/test",
        )
        assert n.update(result) is None

    def test_found_only_hides_illegal(self):
        n = QueryNotifyPrint(color=False, print_found_only=True)
        result = MaigretCheckResult(
            username="test",
            status=MaigretCheckStatus.ILLEGAL,
            site_name="TEST_SITE",
            site_url_user="http://example.com/test",
        )
        assert n.update(result) is None

    def test_skip_check_errors_hides_unknown(self):
        n = QueryNotifyPrint(color=False, skip_check_errors=True)
        result = MaigretCheckResult(
            username="test",
            status=MaigretCheckStatus.UNKNOWN,
            site_name="TEST_SITE",
            site_url_user="http://example.com/test",
        )
        assert n.update(result) is None

    def test_silent_update_returns_nothing_and_prints_nothing(self, capsys):
        n = QueryNotifyPrint(color=False, silent=True)
        assert n.update(_claimed()) is None
        assert capsys.readouterr().out == ""

    def test_unknown_status_value_raises(self):
        n = QueryNotifyPrint(color=False)
        result = _claimed()
        object.__setattr__(result, "status", "not-a-status")
        with pytest.raises(ValueError, match="Unknown Query Status"):
            n.update(result)

    def test_update_stores_the_result(self):
        n = QueryNotifyPrint(color=False)
        result = _claimed()
        n.update(result)
        assert n.result is result

    def test_str_delegates_to_result(self):
        n = QueryNotifyPrint(color=False)
        result = _claimed()
        n.update(result)
        assert str(n) == str(result)


class TestInfo:
    def test_info_no_color_is_plain(self, capsys):
        QueryNotifyPrint(color=False).info("hello")
        out = capsys.readouterr().out
        assert "[*] hello" in out
        assert "\x1b[" not in out

    def test_info_color_uses_blue(self, monkeypatch):
        import maigret.notify as notify_module

        printed = []
        monkeypatch.setattr(notify_module, "_print_encodable", printed.append)
        QueryNotifyPrint(color=True).info("hello")
        assert "hello" in printed[0]
        assert Fore.BLUE in printed[0]
