import pytest

from maigret.sites import MaigretDatabase, MaigretSite
from utils.add_tags import pick_site, update_tags


def _db():
    return MaigretDatabase().load_from_json(
        {
            "engines": {},
            "sites": {
                "Example": {
                    "url": "https://example.com/{username}",
                    "urlMain": "https://example.com",
                    "usernameClaimed": "claimed",
                    "usernameUnclaimed": "unclaimed",
                    "tags": ["coding"],
                }
            },
        }
    )


def _site():
    return MaigretSite(
        "Example",
        {
            "url": "https://example.com/{username}",
            "urlMain": "https://example.com",
            "tags": ["coding"],
        },
    )


def test_pick_site_returns_none_when_nothing_matches():
    assert pick_site(_db(), "NoSuchSite") is None


def test_pick_site_finds_by_name():
    assert pick_site(_db(), "Example").name == "Example"


def test_update_tags_splits_on_bare_commas_and_sorts(monkeypatch):
    site = _site()
    monkeypatch.setattr("builtins.input", lambda prompt: "music, coding,news")
    update_tags(site)
    assert site.tags == ["coding", "music", "news"]


def test_update_tags_drops_empty_entries(monkeypatch):
    site = _site()
    monkeypatch.setattr("builtins.input", lambda prompt: "music,, ")
    update_tags(site)
    assert site.tags == ["music"]


def test_update_tags_disabled_keyword_disables_without_becoming_a_tag(monkeypatch):
    site = _site()
    monkeypatch.setattr("builtins.input", lambda prompt: "music, disabled")
    update_tags(site)
    assert site.disabled is True
    assert site.tags == ["music"]
