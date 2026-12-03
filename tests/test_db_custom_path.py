"""resolve_db_path with a user-supplied (non-default) database file."""

import os.path as path

import pytest

from maigret.db_updater import resolve_db_path


def test_custom_url_is_returned_unchanged():
    url = "https://example.com/custom.json"
    assert resolve_db_path(url, no_autoupdate=True) == url


def test_custom_absolute_path_is_used_as_is(tmp_path):
    f = tmp_path / "custom.json"
    f.write_text("{}", encoding="utf-8")
    assert resolve_db_path(str(f), no_autoupdate=True) == str(f)


def test_custom_relative_path_resolves_against_cwd(tmp_path, monkeypatch):
    f = tmp_path / "custom.json"
    f.write_text("{}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    result = resolve_db_path("custom.json", no_autoupdate=True)
    assert result == path.abspath("custom.json")


def test_missing_custom_file_mentions_both_candidate_paths():
    with pytest.raises(FileNotFoundError, match="also tried"):
        resolve_db_path("definitely-missing-db.json", no_autoupdate=True)


def test_missing_custom_file_raises_file_not_found():
    with pytest.raises(FileNotFoundError, match="Custom database file not found"):
        resolve_db_path("definitely-missing-db.json", no_autoupdate=True)
