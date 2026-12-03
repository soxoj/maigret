"""Site equality, scan stats and database-level id extraction."""

import pytest

from maigret.sites import MaigretDatabase, MaigretSite


def _site(name="Example", **overrides):
    data = {
        "url": "https://example.com/{username}",
        "urlMain": "https://example.com",
        "tags": ["coding"],
    }
    data.update(overrides)
    return MaigretSite(name, data)


def _db(sites):
    return MaigretDatabase().load_from_json({"engines": {}, "sites": sites})


class TestSiteEquality:
    def test_equal_sites_compare_equal(self):
        assert _site() == _site()

    def test_different_url_breaks_equality(self):
        assert _site() != _site(url="https://other.example.com/{username}",
                                urlMain="https://other.example.com")

    def test_different_tags_do_not_break_equality(self):
        # tags are descriptive metadata, not part of the check definition
        assert _site() == _site(tags=["gaming"])

    def test_different_engine_breaks_equality(self):
        a = _site()
        b = _site()
        b.engine = "phpBB"
        assert a != b

    def test_site_equals_its_own_name_case_insensitively(self):
        assert _site("Example") == "example"

    def test_site_equals_its_main_url(self):
        assert _site() == "https://example.com"

    def test_site_matches_profile_url_by_substring(self):
        assert _site() == "https://example.com/someuser"

    def test_site_does_not_match_unrelated_string(self):
        assert _site() != "https://unrelated.org/someuser"

    def test_site_unequal_to_arbitrary_object(self):
        assert _site() != 42


class TestScanStats:
    def test_stats_count_presence_flags(self):
        db = _db({
            "A": {"url": "https://a.com/{username}", "stats": {"presense_flag": "u1"}},
            "B": {"url": "https://b.com/{username}", "stats": {"presense_flag": "u1"}},
            "C": {"url": "https://c.com/{username}", "stats": {"presense_flag": "u2"}},
        })
        assert db.get_scan_stats({}) == {"u1": 2, "u2": 1}

    def test_stats_ignore_sites_without_flag(self):
        db = _db({
            "A": {"url": "https://a.com/{username}", "stats": {}},
            "B": {"url": "https://b.com/{username}", "stats": {"presense_flag": "u1"}},
        })
        assert db.get_scan_stats({}) == {"u1": 1}

    def test_stats_default_to_whole_database(self):
        db = _db({
            "A": {"url": "https://a.com/{username}", "stats": {"presense_flag": "u1"}},
        })
        assert db.get_scan_stats(None) == {"u1": 1}


class TestExtractIdsFromUrl:
    def test_extracts_username_and_type(self):
        db = _db({
            "Example": {
                "url": "https://example.com/{username}",
                "urlMain": "https://example.com",
            }
        })
        assert db.extract_ids_from_url("https://example.com/someuser") == {
            "someuser": "username"
        }

    def test_ignores_urls_no_site_matches(self):
        db = _db({
            "Example": {
                "url": "https://example.com/{username}",
                "urlMain": "https://example.com",
            }
        })
        assert db.extract_ids_from_url("https://unrelated.org/someuser") == {}


class TestLoadFromHttpErrors:
    def test_invalid_json_raises_value_error(self, monkeypatch):
        db = MaigretDatabase()

        class FakeResponse:
            status_code = 200

            def json(self):
                raise ValueError("no json here")

        import requests
        monkeypatch.setattr(requests, "get", lambda *a, **kw: FakeResponse())

        with pytest.raises(ValueError, match="Problem parsing json"):
            db.load_from_http("https://example.com/data.json")

    def test_http_error_raises_file_not_found(self, monkeypatch):
        db = MaigretDatabase()

        class FakeResponse:
            status_code = 404

        import requests
        monkeypatch.setattr(requests, "get", lambda *a, **kw: FakeResponse())

        with pytest.raises(FileNotFoundError, match="Bad response"):
            db.load_from_http("https://example.com/data.json")

    def test_request_failure_raises_file_not_found(self, monkeypatch):
        db = MaigretDatabase()

        import requests
        def boom(*a, **kw):
            raise requests.ConnectionError("refused")
        monkeypatch.setattr(requests, "get", boom)

        with pytest.raises(FileNotFoundError, match="Problem while attempting"):
            db.load_from_http("https://example.com/data.json")

    def test_non_http_url_raises_file_not_found(self):
        db = MaigretDatabase()
        with pytest.raises(FileNotFoundError, match="Invalid data file URL"):
            db.load_from_http("ftp://example.com/data.json")


class TestLoadFromPath:
    def test_http_path_dispatches_to_http_loader(self, monkeypatch):
        db = MaigretDatabase()
        called = {}
        monkeypatch.setattr(
            MaigretDatabase,
            "load_from_http",
            lambda self, url, proxy=None: called.setdefault("http", url) or self,
        )
        db.load_from_path("https://example.com/data.json")
        assert called["http"] == "https://example.com/data.json"

    def test_local_path_dispatches_to_file_loader(self, monkeypatch, tmp_path):
        db = MaigretDatabase()
        called = {}
        monkeypatch.setattr(
            MaigretDatabase,
            "load_from_file",
            lambda self, filename: called.setdefault("file", filename) or self,
        )
        db.load_from_path(str(tmp_path / "data.json"))
        assert called["file"].endswith("data.json")


class TestLoadFromFileErrors:
    def test_missing_file_raises_file_not_found(self, tmp_path):
        db = MaigretDatabase()
        with pytest.raises(FileNotFoundError, match="Problem while attempting"):
            db.load_from_file(str(tmp_path / "nope.json"))

    def test_invalid_json_raises_value_error(self, tmp_path):
        bad = tmp_path / "bad.json"
        bad.write_text("{not json", encoding="utf-8")
        db = MaigretDatabase()
        with pytest.raises(ValueError, match="Problem parsing json"):
            db.load_from_file(str(bad))
