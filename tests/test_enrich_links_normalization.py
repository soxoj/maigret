"""URL mutation enrichment (--enrich) must normalize extracted links like the primary check."""

import logging
import pytest

from maigret import checking
from maigret.result import MaigretCheckResult, MaigretCheckStatus
from maigret.sites import MaigretSite


class _StubChecker:
    headers = {}
    timeout = 5

    def prepare(self, **kwargs):
        pass

    async def check(self):
        return "<html>profile</html>", 200, None


def _make_site_and_results():
    site = MaigretSite(
        "Example",
        {
            "url": "https://example.com/{username}",
            "urlMain": "https://example.com/",
            "checkType": "status_code",
        },
    )
    status = MaigretCheckResult(
        "alice",
        "Example",
        "https://example.com/alice",
        MaigretCheckStatus.CLAIMED,
    )
    results_info = {
        "url_user": "https://example.com/alice",
        "status": status,
        "ids_links": [],
        "ids_usernames": {},
    }
    return site, results_info


@pytest.mark.asyncio
async def test_run_url_mutations_plain_string_links_not_split_into_chars(monkeypatch):
    site, results_info = _make_site_and_results()
    monkeypatch.setattr(
        checking,
        "mutate_url",
        lambda url: [("https://example.com/alice/about", {})],
    )
    monkeypatch.setattr(
        checking,
        "extract_ids_data",
        lambda html, logger, s, u=None: {"links": "https://twitter.com/alice"},
    )

    await checking.run_url_mutations(
        _StubChecker(), site, results_info, {}, logging.getLogger("test")
    )

    assert results_info["ids_links"] == ["https://twitter.com/alice"]


@pytest.mark.asyncio
async def test_run_url_mutations_plain_string_links_with_website_does_not_drop_links(
    monkeypatch,
):
    site, results_info = _make_site_and_results()
    monkeypatch.setattr(
        checking,
        "mutate_url",
        lambda url: [("https://example.com/alice/about", {})],
    )
    monkeypatch.setattr(
        checking,
        "extract_ids_data",
        lambda html, logger, s, u=None: {
            "links": "https://twitter.com/alice",
            "website": "https://alice.dev",
        },
    )

    await checking.run_url_mutations(
        _StubChecker(), site, results_info, {}, logging.getLogger("test")
    )

    assert results_info["ids_links"] == [
        "https://twitter.com/alice",
        "https://alice.dev",
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_website", [None, "", "   "])
async def test_run_url_mutations_skips_empty_or_none_website(monkeypatch, bad_website):
    site, results_info = _make_site_and_results()
    monkeypatch.setattr(
        checking,
        "mutate_url",
        lambda url: [("https://example.com/alice/about", {})],
    )
    monkeypatch.setattr(
        checking,
        "extract_ids_data",
        lambda html, logger, s, u=None: {
            "links": "['https://github.com/alice']",
            "website": bad_website,
        },
    )

    await checking.run_url_mutations(
        _StubChecker(), site, results_info, {}, logging.getLogger("test")
    )

    assert results_info["ids_links"] == ["https://github.com/alice"]
