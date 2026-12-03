"""Smaller MaigretSite/MaigretDatabase behaviors."""

import json

import pytest

from maigret.sites import MaigretDatabase, MaigretSite


def _site(name="Example", **overrides):
    data = {
        "url": "https://example.com/{username}",
        "urlMain": "https://example.com",
    }
    data.update(overrides)
    return MaigretSite(name, data)


class TestPrettyName:
    def test_plain_name_without_source(self):
        assert _site("Example").pretty_name == "Example"

    def test_source_shown_in_brackets(self):
        assert _site("Example", source="Tor").pretty_name == "Example [Tor]"


class TestSiteUpdate:
    def test_update_applies_fields(self):
        site = _site()
        site.update({"disabled": True, "tags": ["gaming"]})
        assert site.disabled is True
        assert site.tags == ["gaming"]

    def test_update_refreshes_url_detector(self):
        site = _site()
        site.update({"url": "https://new.example.com/{username}"})
        assert site.detect_username("https://new.example.com/bob") == "bob"
        assert site.detect_username("https://example.com/bob") is None

    def test_update_returns_self(self):
        site = _site()
        assert site.update({}) is site


class TestContains:
    def test_contains_by_name(self):
        db = MaigretDatabase().load_from_json(
            {"engines": {}, "sites": {"Example": {"url": "https://example.com/{username}"}}}
        )
        assert "Example" in db

    def test_not_contains_unknown_name(self):
        db = MaigretDatabase().load_from_json(
            {"engines": {}, "sites": {"Example": {"url": "https://example.com/{username}"}}}
        )
        assert "Nope" not in db


class TestLoadFromStr:
    def test_invalid_json_raises_value_error(self):
        db = MaigretDatabase()
        with pytest.raises(ValueError, match="Problem parsing json contents from str"):
            db.load_from_str("{broken")

    def test_valid_json_loads(self):
        db = MaigretDatabase().load_from_str(
            json.dumps({"engines": {}, "sites": {"A": {"url": "https://a.com/{username}"}}})
        )
        assert "A" in db


class TestLoadFromJsonErrors:
    def test_site_referencing_an_unknown_engine_raises_value_error(self):
        db = MaigretDatabase()
        with pytest.raises(ValueError, match="Missing attribute"):
            db.load_from_json(
                {
                    "engines": {},
                    "sites": {"Broken": {"url": "https://x.com/{username}", "engine": "Nope"}},
                }
            )


class TestSaveToFile:
    def test_url_filename_is_a_noop(self):
        db = MaigretDatabase().load_from_json(
            {"engines": {}, "sites": {"A": {"url": "https://a.com/{username}"}}}
        )
        # Saving to a URL is not supported; it must not raise or write anywhere.
        assert db.save_to_file("https://example.com/data.json") is db

    def test_roundtrip_preserves_sites_and_tags(self, tmp_path):
        db = MaigretDatabase().load_from_json(
            {
                "engines": {},
                "sites": {"A": {"url": "https://a.com/{username}", "tags": ["coding"]}},
            }
        )
        out = tmp_path / "out.json"
        db.save_to_file(str(out))
        data = json.loads(out.read_text(encoding="utf-8"))
        assert "A" in data["sites"]
        assert data["sites"]["A"]["tags"] == ["coding"]
