"""Intro and donate banner formatting."""

import maigret.notify as notify


class TestIntroBanner:
    def test_plain_banner_carries_the_tagline(self, capsys):
        notify.print_intro_banner(no_color=True)
        out = capsys.readouterr().out
        assert "MAIGRET" in out
        assert "collect a dossier" in out
        assert "\x1b[" not in out

    def test_colored_banner_wraps_the_tagline(self, monkeypatch):
        printed = []
        monkeypatch.setattr(notify, "_print_encodable", printed.append)
        notify.print_intro_banner(no_color=False)
        assert "MAIGRET" in printed[0]
        assert "\x1b[" in printed[0]

    def test_silent_prints_nothing(self, capsys):
        notify.print_intro_banner(silent=True)
        assert capsys.readouterr().out == ""


class TestDonateBanner:
    def test_silent_prints_nothing(self, capsys):
        notify.print_donate_banner(silent=True)
        assert capsys.readouterr().out == ""

    def test_piped_output_points_at_the_agents_doc(self, capsys):
        # pytest's captured stdout is not a TTY, so this exercises the
        # piped branch: one line, no banner, no color codes.
        notify.print_donate_banner()
        out = capsys.readouterr().out
        assert notify.AGENTS_DOCS_URL in out
        assert "Patreon" not in out
        assert "\x1b[" not in out

    def test_terminal_plain_banner_has_the_link(self, monkeypatch):
        monkeypatch.setattr(notify.sys.stdout, "isatty", lambda: True)
        printed = []
        monkeypatch.setattr(notify, "_print_encodable", printed.append)
        notify.print_donate_banner(no_color=True)
        assert notify.PATREON_URL in printed[0]
        assert "\x1b[" not in printed[0]

    def test_terminal_colored_banner_wraps_the_link(self, monkeypatch):
        monkeypatch.setattr(notify.sys.stdout, "isatty", lambda: True)
        printed = []
        monkeypatch.setattr(notify, "_print_encodable", printed.append)
        notify.print_donate_banner(no_color=False)
        assert notify.PATREON_URL in printed[0]
        assert "\x1b[" in printed[0]


class TestFormatHelpers:
    def test_format_intro_plain(self):
        text = notify._format_intro(use_color=False)
        assert text.startswith("[+] MAIGRET")

    def test_format_donate_plain_has_two_lines(self):
        text = notify._format_donate_banner(use_color=False)
        lines = text.splitlines()
        assert len(lines) == 2
        assert notify.PATREON_URL in lines[1]

    def test_format_donate_colored_keeps_the_url(self):
        text = notify._format_donate_banner(use_color=True)
        assert notify.PATREON_URL in text
