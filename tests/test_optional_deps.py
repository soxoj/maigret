"""Maigret must start and run when alive_progress and socid_extractor are absent.

Neither package is in Debian or Kali, so a distribution build ships Maigret
without them (https://bugs.kali.org/view.php?id=9841). The progress bar and the
id extractor are extras, not requirements, and their absence must not stop the
package from importing or the CLI from starting.
"""

import os
import subprocess
import sys

import pytest

from maigret import checking, maigret as maigret_module

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BLOCKED = ("alive_progress", "socid_extractor")


def _run_without_packages(code: str, blocked=BLOCKED):
    """Run `code` in a fresh interpreter where `blocked` cannot import."""
    script = (
        "import sys\n"
        f"for _name in {tuple(blocked)!r}:\n"
        "    sys.modules[_name] = None\n"
        + code
    )
    return subprocess.run(
        [sys.executable, "-c", script],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_package_imports_without_the_two_packages():
    result = _run_without_packages(
        "import maigret.checking\n"
        "import maigret.maigret\n"
        "import maigret.report\n"
        "import maigret.web\n"
        "print('imported')\n"
    )
    assert result.returncode == 0, result.stderr
    assert "imported" in result.stdout


def test_cli_starts_without_the_two_packages():
    result = _run_without_packages(
        "from maigret.maigret import setup_arguments_parser\n"
        "from maigret.settings import Settings\n"
        "settings = Settings()\n"
        "settings.load()\n"
        "parser = setup_arguments_parser(settings)\n"
        "print(parser.parse_args(['someuser']).username)\n"
    )
    assert result.returncode == 0, result.stderr
    assert "someuser" in result.stdout


def test_version_banner_says_socid_extractor_is_not_installed():
    result = _run_without_packages(
        "from maigret.maigret import setup_arguments_parser\n"
        "from maigret.settings import Settings\n"
        "settings = Settings()\n"
        "settings.load()\n"
        "parser = setup_arguments_parser(settings)\n"
        "parser.parse_args(['--version'])\n"
    )
    combined = result.stdout + result.stderr
    assert "Socid-extractor:  not installed" in combined, combined


def test_parse_url_fails_up_front_without_socid_extractor():
    result = _run_without_packages(
        "import sys\n"
        "sys.argv = ['maigret', '--parse', 'https://example.com/someuser', 'someuser']\n"
        "import asyncio\n"
        "from maigret.maigret import main\n"
        "asyncio.run(main())\n"
    )
    assert result.returncode == 2, result.stderr
    assert "socid_extractor is not installed" in result.stderr


def test_extract_ids_data_is_empty_without_socid_extractor(monkeypatch):
    monkeypatch.setattr(checking, "extract", None)
    site = type("Site", (), {"name": "Example"})()
    assert checking.extract_ids_data("<html></html>", _NullLogger(), site) == {}


@pytest.mark.asyncio
async def test_url_mutations_are_skipped_without_socid_extractor(monkeypatch):
    monkeypatch.setattr(checking, "mutate_url", None)
    site = type("Site", (), {"name": "Example"})()
    results_info = {"url_user": "https://example.com/someuser"}
    # Returns before it touches the checker or the result, so both can be None.
    assert await checking.run_url_mutations(None, site, results_info, {}, _NullLogger()) is None


def test_startup_error_names_the_missing_module():
    # A distribution user has no pip: the message has to name the library.
    result = _run_without_packages("import maigret\n", blocked=("aiodns",))
    assert result.returncode != 0
    # The chained traceback always mentions the module; the message itself is
    # the last line, and that is what a user reads first.
    message = next(
        line for line in result.stderr.splitlines() if line.startswith("ImportError:")
    )
    assert "aiodns" in message, message
    assert "pip install -U maigret" in result.stderr


def test_progress_bar_is_silent_without_alive_progress(monkeypatch):
    monkeypatch.setattr(checking, "alive_bar", None)
    with checking._progress_bar(3, title="Searching", ctrl_c=False) as bar:
        bar()
        bar()


def test_progress_bar_uses_alive_progress_when_installed(monkeypatch):
    calls = []

    def fake_alive_bar(total, **kwargs):
        calls.append((total, kwargs))
        return checking._SilentProgress()

    monkeypatch.setattr(checking, "alive_bar", fake_alive_bar)
    with checking._progress_bar(3, title="Searching", ctrl_c=False):
        pass
    assert calls == [(3, {"title": "Searching", "ctrl_c": False})]


class _NullLogger:
    def warning(self, *args, **kwargs):
        pass

    def debug(self, *args, **kwargs):
        pass

    def info(self, *args, **kwargs):
        pass

    def error(self, *args, **kwargs):
        pass
