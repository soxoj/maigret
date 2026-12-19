import asyncio
import logging

from maigret.sites import MaigretSite
from utils import check_engines


def _site():
    return MaigretSite(
        "Example",
        {
            "url": "https://example.com/{username}",
            "urlMain": "https://example.com",
            "usernameClaimed": "claimed",
            "usernameUnclaimed": "unclaimed",
        },
    )


def _logger():
    return logging.getLogger("test-check-engines")


def test_update_site_data_applies_disabled(monkeypatch):
    async def fake_self_check(site, logger, semaphore, db, silent=False):
        assert silent is True
        return {"disabled": True, "issues": []}

    monkeypatch.setattr(check_engines, "site_self_check", fake_self_check)
    site = _site()
    asyncio.run(check_engines.update_site_data("Example", site, None, _logger()))
    assert site.disabled is True


def test_update_site_data_keeps_healthy_site_enabled(monkeypatch):
    async def fake_self_check(site, logger, semaphore, db, silent=False):
        return {"disabled": False, "issues": ["some note"]}

    monkeypatch.setattr(check_engines, "site_self_check", fake_self_check)
    site = _site()
    asyncio.run(check_engines.update_site_data("Example", site, None, _logger()))
    assert site.disabled is False


class _FakeResponse:
    def __init__(self, text):
        self._text = text

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def text(self):
        return self._text


class _FakeSession:
    def __init__(self, text=None, error=None):
        self._text = text
        self._error = error

    def get(self, url, allow_redirects, timeout):
        if self._error is not None:
            raise self._error
        return _FakeResponse(self._text)


def test_check_engine_of_site_detects_marker():
    found: list = []
    ok = asyncio.run(
        check_engines.check_engine_of_site(
            "Example",
            found,
            _FakeSession(text="<html>Powered by phpBB</html>"),
            "https://example.com",
            ["phpBB"],
            asyncio.Semaphore(1),
            _logger(),
        )
    )
    assert ok is True
    assert found == ["Example"]


def test_check_engine_of_site_misses_other_engines():
    found: list = []
    ok = asyncio.run(
        check_engines.check_engine_of_site(
            "Example",
            found,
            _FakeSession(text="<html>hello</html>"),
            "https://example.com",
            ["phpBB"],
            asyncio.Semaphore(1),
            _logger(),
        )
    )
    assert ok is False
    assert found == []


def test_check_engine_of_site_survives_request_errors():
    found: list = []
    ok = asyncio.run(
        check_engines.check_engine_of_site(
            "Example",
            found,
            _FakeSession(error=OSError("connection reset")),
            "https://example.com",
            ["phpBB"],
            asyncio.Semaphore(1),
            _logger(),
        )
    )
    assert ok is False
    assert found == []
