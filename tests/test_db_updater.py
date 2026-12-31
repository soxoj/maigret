"""Tests for the database auto-update system."""

import json
import os
import hashlib
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, MagicMock

import pytest
import requests

from maigret.db_updater import (
    _parse_version,
    _needs_check,
    _fetch_meta,
    _is_version_compatible,
    _is_update_available,
    _load_state,
    _save_state,
    _best_local,
    _now_iso,
    resolve_db_path,
    force_update,
    CACHED_DB_PATH,
    BUNDLED_DB_PATH,
    STATE_PATH,
    MAIGRET_HOME,
)


def test_parse_version():
    assert _parse_version("0.5.0") == (0, 5, 0)
    assert _parse_version("1.2.3") == (1, 2, 3)
    assert _parse_version("bad") == (0, 0, 0)
    assert _parse_version("") == (0, 0, 0)


def test_needs_check_no_state():
    assert _needs_check({}, 24) is True


def test_needs_check_recent():
    state = {"last_check_at": _now_iso()}
    assert _needs_check(state, 24) is False


def test_needs_check_expired():
    old_time = (datetime.now(timezone.utc) - timedelta(hours=25)).strftime("%Y-%m-%dT%H:%M:%SZ")
    state = {"last_check_at": old_time}
    assert _needs_check(state, 24) is True


def test_needs_check_corrupt():
    state = {"last_check_at": "not-a-date"}
    assert _needs_check(state, 24) is True


def test_version_compatible():
    with patch("maigret.db_updater.__version__", "0.5.0"):
        assert _is_version_compatible({"min_maigret_version": "0.5.0"}) is True
        assert _is_version_compatible({"min_maigret_version": "0.4.0"}) is True
        assert _is_version_compatible({"min_maigret_version": "0.6.0"}) is False
        assert _is_version_compatible({}) is True  # missing field = compatible


def test_update_available_no_cache(tmp_path):
    with patch("maigret.db_updater.CACHED_DB_PATH", str(tmp_path / "nonexistent.json")):
        assert _is_update_available({"updated_at": "2026-01-01T00:00:00Z"}, {}) is True


def test_update_available_newer(tmp_path):
    cache = tmp_path / "data.json"
    cache.write_text("{}")
    with patch("maigret.db_updater.CACHED_DB_PATH", str(cache)):
        state = {"last_meta": {"updated_at": "2026-01-01T00:00:00Z"}}
        meta = {"updated_at": "2026-02-01T00:00:00Z"}
        assert _is_update_available(meta, state) is True


def test_update_available_same(tmp_path):
    cache = tmp_path / "data.json"
    cache.write_text("{}")
    with patch("maigret.db_updater.CACHED_DB_PATH", str(cache)):
        state = {"last_meta": {"updated_at": "2026-01-01T00:00:00Z"}}
        meta = {"updated_at": "2026-01-01T00:00:00Z"}
        assert _is_update_available(meta, state) is False


def test_load_state_missing(tmp_path):
    with patch("maigret.db_updater.STATE_PATH", str(tmp_path / "missing.json")):
        assert _load_state() == {}


def test_load_state_corrupt(tmp_path):
    corrupt = tmp_path / "state.json"
    corrupt.write_text("not json{{{")
    with patch("maigret.db_updater.STATE_PATH", str(corrupt)):
        assert _load_state() == {}


def test_save_and_load_state(tmp_path):
    state_file = tmp_path / "state.json"
    with patch("maigret.db_updater.STATE_PATH", str(state_file)):
        with patch("maigret.db_updater.MAIGRET_HOME", str(tmp_path)):
            _save_state({"last_check_at": "2026-01-01T00:00:00Z"})
            loaded = _load_state()
            assert loaded["last_check_at"] == "2026-01-01T00:00:00Z"


def test_best_local_with_valid_cache(tmp_path):
    cache = tmp_path / "data.json"
    cache.write_text('{"sites": {}, "engines": {}, "tags": []}')
    with patch("maigret.db_updater.CACHED_DB_PATH", str(cache)), \
            patch("maigret.db_updater.STATE_PATH", str(tmp_path / "missing.json")):
        assert _best_local() == str(cache)


def _cache_and_state(tmp_path, cached_date, bundled_date):
    cache = tmp_path / "data.json"
    cache.write_text('{"sites": {}, "engines": {}, "tags": []}')
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"last_meta": {"updated_at": cached_date}}))
    meta = tmp_path / "db_meta.json"
    meta.write_text(json.dumps({"updated_at": bundled_date}))
    return patch("maigret.db_updater.CACHED_DB_PATH", str(cache)), \
        patch("maigret.db_updater.STATE_PATH", str(state)), \
        patch("maigret.db_updater.BUNDLED_META_PATH", str(meta))


def test_best_local_prefers_newer_bundled_db(tmp_path):
    p1, p2, p3 = _cache_and_state(tmp_path, "2026-01-01T00:00:00Z", "2026-12-01T00:00:00Z")
    with p1, p2, p3:
        assert _best_local() == BUNDLED_DB_PATH


def test_best_local_keeps_a_locally_edited_cache(tmp_path):
    p1, p2, p3 = _cache_and_state(tmp_path, "2026-01-01T00:00:00Z", "2026-12-01T00:00:00Z")
    state = tmp_path / "state.json"
    downloaded = hashlib.sha256(b'{"sites": {"Old": {}}, "engines": {}, "tags": []}').hexdigest()
    state.write_text(json.dumps({"last_meta": {"updated_at": "2026-01-01T00:00:00Z"},
                                 "cached_db_sha256": downloaded}))
    with p1, p2, p3:
        assert _best_local() == str(tmp_path / "data.json")


def test_best_local_drops_an_untouched_old_cache(tmp_path):
    p1, p2, p3 = _cache_and_state(tmp_path, "2026-01-01T00:00:00Z", "2026-12-01T00:00:00Z")
    state = tmp_path / "state.json"
    untouched = hashlib.sha256((tmp_path / "data.json").read_bytes()).hexdigest()
    state.write_text(json.dumps({"last_meta": {"updated_at": "2026-01-01T00:00:00Z"},
                                 "cached_db_sha256": untouched}))
    with p1, p2, p3:
        assert _best_local() == BUNDLED_DB_PATH


def test_best_local_keeps_newer_cache(tmp_path):
    p1, p2, p3 = _cache_and_state(tmp_path, "2026-12-01T00:00:00Z", "2026-01-01T00:00:00Z")
    with p1, p2, p3:
        assert _best_local() == str(tmp_path / "data.json")


def test_best_local_with_corrupt_cache(tmp_path):
    cache = tmp_path / "data.json"
    cache.write_text("not json")
    with patch("maigret.db_updater.CACHED_DB_PATH", str(cache)):
        assert _best_local() == BUNDLED_DB_PATH


def test_best_local_no_cache(tmp_path):
    with patch("maigret.db_updater.CACHED_DB_PATH", str(tmp_path / "missing.json")):
        assert _best_local() == BUNDLED_DB_PATH


def test_resolve_db_path_custom_url():
    result = resolve_db_path("https://example.com/db.json")
    assert result == "https://example.com/db.json"


def test_resolve_db_path_custom_file(tmp_path):
    custom_db = tmp_path / "custom" / "path.json"
    custom_db.parent.mkdir(parents=True)
    custom_db.write_text("{}")
    result = resolve_db_path(str(custom_db))
    assert result.endswith(os.path.join("custom", "path.json"))


def test_resolve_db_path_no_autoupdate(tmp_path):
    with patch("maigret.db_updater.CACHED_DB_PATH", str(tmp_path / "missing.json")):
        result = resolve_db_path("resources/data.json", no_autoupdate=True)
        assert result == BUNDLED_DB_PATH


def test_resolve_db_path_no_autoupdate_with_cache(tmp_path):
    cache = tmp_path / "data.json"
    cache.write_text('{"sites": {}, "engines": {}, "tags": []}')
    with patch("maigret.db_updater.CACHED_DB_PATH", str(cache)):
        result = resolve_db_path("resources/data.json", no_autoupdate=True)
        assert result == str(cache)


@patch("maigret.db_updater._fetch_meta")
def test_resolve_db_path_network_failure(mock_fetch, tmp_path):
    mock_fetch.return_value = None
    with patch("maigret.db_updater.MAIGRET_HOME", str(tmp_path)):
        with patch("maigret.db_updater.STATE_PATH", str(tmp_path / "state.json")):
            with patch("maigret.db_updater.CACHED_DB_PATH", str(tmp_path / "missing.json")):
                result = resolve_db_path("resources/data.json")
                assert result == BUNDLED_DB_PATH


# --- force_update tests ---


@patch("maigret.db_updater._fetch_meta")
def test_force_update_network_failure(mock_fetch, tmp_path):
    mock_fetch.return_value = None
    with patch("maigret.db_updater.MAIGRET_HOME", str(tmp_path)):
        with patch("maigret.db_updater.STATE_PATH", str(tmp_path / "state.json")):
            assert force_update() is False


@patch("maigret.db_updater._fetch_meta")
def test_force_update_incompatible_version(mock_fetch, tmp_path):
    mock_fetch.return_value = {"min_maigret_version": "99.0.0", "sites_count": 100}
    with patch("maigret.db_updater.MAIGRET_HOME", str(tmp_path)):
        with patch("maigret.db_updater.STATE_PATH", str(tmp_path / "state.json")):
            assert force_update() is False


@patch("maigret.db_updater._download_and_verify")
@patch("maigret.db_updater._fetch_meta")
def test_force_update_success(mock_fetch, mock_download, tmp_path):
    mock_fetch.return_value = {
        "min_maigret_version": "0.1.0",
        "sites_count": 3200,
        "updated_at": "2099-01-01T00:00:00Z",
        "data_url": "https://example.com/data.json",
        "data_sha256": "abc123",
    }
    mock_download.return_value = str(tmp_path / "data.json")
    with patch("maigret.db_updater.MAIGRET_HOME", str(tmp_path)):
        with patch("maigret.db_updater.STATE_PATH", str(tmp_path / "state.json")):
            with patch("maigret.db_updater.CACHED_DB_PATH", str(tmp_path / "missing.json")):
                assert force_update() is True
                state = _load_state()
                assert state["last_meta"]["sites_count"] == 3200


@patch("maigret.db_updater._fetch_meta")
def test_force_update_already_up_to_date(mock_fetch, tmp_path):
    cache = tmp_path / "data.json"
    cache.write_text('{"sites": {}, "engines": {}, "tags": []}')
    state_file = tmp_path / "state.json"
    state_file.write_text(json.dumps({
        "last_check_at": _now_iso(),
        "last_meta": {"updated_at": "2026-01-01T00:00:00Z", "sites_count": 3000},
    }))
    mock_fetch.return_value = {
        "min_maigret_version": "0.1.0",
        "sites_count": 3000,
        "updated_at": "2026-01-01T00:00:00Z",
    }
    with patch("maigret.db_updater.MAIGRET_HOME", str(tmp_path)):
        with patch("maigret.db_updater.STATE_PATH", str(state_file)):
            with patch("maigret.db_updater.CACHED_DB_PATH", str(cache)):
                assert force_update() is False


@patch("maigret.db_updater._download_and_verify")
@patch("maigret.db_updater._fetch_meta")
def test_force_update_download_fails(mock_fetch, mock_download, tmp_path):
    mock_fetch.return_value = {
        "min_maigret_version": "0.1.0",
        "sites_count": 3200,
        "updated_at": "2099-01-01T00:00:00Z",
        "data_url": "https://example.com/data.json",
        "data_sha256": "abc123",
    }
    mock_download.return_value = None
    with patch("maigret.db_updater.MAIGRET_HOME", str(tmp_path)):
        with patch("maigret.db_updater.STATE_PATH", str(tmp_path / "state.json")):
            with patch("maigret.db_updater.CACHED_DB_PATH", str(tmp_path / "missing.json")):
                assert force_update() is False


# --- proxy plumbing (issue #3108) ---

PROXY = "socks5://127.0.0.1:9050"
# PySocks, like libcurl, needs socks5h:// to resolve hostnames at the proxy.
PROXIED = {"http": "socks5h://127.0.0.1:9050", "https": "socks5h://127.0.0.1:9050"}


def _response(payload: bytes):
    response = MagicMock()
    response.status_code = 200
    response.content = payload
    response.json.return_value = json.loads(payload)
    return response


@patch("maigret.db_updater.requests.get")
def test_fetch_meta_without_proxy_keeps_environment_in_charge(mock_get):
    mock_get.return_value = _response(b'{"sites_count": 1}')
    assert _fetch_meta("https://example.com/db_meta.json") == {"sites_count": 1}
    # HTTP_PROXY / HTTPS_PROXY must still be honoured when --proxy is unset
    assert mock_get.call_args.kwargs["proxies"] is None


@patch("maigret.db_updater.requests.get")
def test_resolve_db_path_sends_every_request_through_the_proxy(mock_get, tmp_path):
    payload = json.dumps({"sites": {}, "engines": {}, "tags": []}).encode()
    meta = {
        "min_maigret_version": "0.1.0",
        "sites_count": 3200,
        "updated_at": "2099-01-01T00:00:00Z",
        "data_url": "https://example.com/data.json",
        "data_sha256": hashlib.sha256(payload).hexdigest(),
    }
    mock_get.side_effect = [_response(json.dumps(meta).encode()), _response(payload)]
    cached = tmp_path / "data.json"
    with patch("maigret.db_updater.MAIGRET_HOME", str(tmp_path)):
        with patch("maigret.db_updater.STATE_PATH", str(tmp_path / "state.json")):
            with patch("maigret.db_updater.CACHED_DB_PATH", str(cached)):
                assert resolve_db_path("resources/data.json", proxy=PROXY) == str(cached)

    # the meta check and the database download both leave through the proxy
    assert len(mock_get.call_args_list) == 2
    assert [call.kwargs["proxies"] for call in mock_get.call_args_list] == [PROXIED, PROXIED]


@patch("maigret.db_updater.requests.get")
def test_resolve_db_path_keeps_local_db_when_the_proxy_is_down(mock_get, tmp_path):
    mock_get.side_effect = requests.exceptions.ConnectionError("proxy refused")
    with patch("maigret.db_updater.MAIGRET_HOME", str(tmp_path)):
        with patch("maigret.db_updater.STATE_PATH", str(tmp_path / "state.json")):
            with patch("maigret.db_updater.CACHED_DB_PATH", str(tmp_path / "missing.json")):
                assert resolve_db_path("resources/data.json", proxy=PROXY) == BUNDLED_DB_PATH

    # exactly one attempt, through the proxy: a direct retry would leak the IP
    assert mock_get.call_count == 1
    assert mock_get.call_args.kwargs["proxies"] == PROXIED


@patch("maigret.db_updater._download_and_verify")
@patch("maigret.db_updater._fetch_meta")
def test_force_update_passes_proxy_down(mock_fetch, mock_download, tmp_path):
    mock_fetch.return_value = {
        "min_maigret_version": "0.1.0",
        "sites_count": 3200,
        "updated_at": "2099-01-01T00:00:00Z",
        "data_url": "https://example.com/data.json",
        "data_sha256": "abc123",
    }
    mock_download.return_value = str(tmp_path / "data.json")
    with patch("maigret.db_updater.MAIGRET_HOME", str(tmp_path)):
        with patch("maigret.db_updater.STATE_PATH", str(tmp_path / "state.json")):
            with patch("maigret.db_updater.CACHED_DB_PATH", str(tmp_path / "missing.json")):
                assert force_update(proxy=PROXY) is True

    assert mock_fetch.call_args.kwargs["proxy"] == PROXY
    assert mock_download.call_args.kwargs["proxy"] == PROXY


def test_bundled_db_meta_matches_data_json():
    # Clients reject a download whose hash differs from db_meta.json, so a
    # stale meta on main leaves every user on their old cached database.
    resources = os.path.dirname(BUNDLED_DB_PATH)
    with open(BUNDLED_DB_PATH, "rb") as f:
        raw = f.read()
    with open(os.path.join(resources, "db_meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    assert meta["data_sha256"] == hashlib.sha256(raw).hexdigest(), (
        "db_meta.json is stale: run `python utils/generate_db_meta.py` and commit it"
    )
    assert meta["sites_count"] == len(json.loads(raw)["sites"])


@patch("maigret.db_updater.requests.get")
def test_failed_download_does_not_postpone_the_next_check(mock_get, tmp_path):
    meta = {
        "min_maigret_version": "0.1.0",
        "sites_count": 1,
        "updated_at": "2099-01-01T00:00:00Z",
        "data_url": "https://example.com/data.json",
        "data_sha256": "not-the-hash-of-the-payload",
    }
    payload = json.dumps({"sites": {}, "engines": {}, "tags": []}).encode()
    mock_get.side_effect = [_response(json.dumps(meta).encode()), _response(payload)]
    state_path = tmp_path / "state.json"
    with patch("maigret.db_updater.MAIGRET_HOME", str(tmp_path)):
        with patch("maigret.db_updater.STATE_PATH", str(state_path)):
            with patch("maigret.db_updater.CACHED_DB_PATH", str(tmp_path / "missing.json")):
                assert resolve_db_path("resources/data.json") == BUNDLED_DB_PATH
                assert _needs_check(_load_state(), 24) is True


@pytest.mark.parametrize("content", [b"[1, 2]", b"null", b'"sites"', b"\xff\xfe\x00"])
def test_best_local_ignores_cache_that_is_not_a_database(tmp_path, content):
    cache = tmp_path / "data.json"
    cache.write_bytes(content)
    with patch("maigret.db_updater.CACHED_DB_PATH", str(cache)):
        assert _best_local() == BUNDLED_DB_PATH


@pytest.mark.parametrize("payload", [[1], "text", None, 5])
@patch("maigret.db_updater.requests.get")
def test_fetch_meta_rejects_a_response_that_is_not_an_object(mock_get, payload):
    mock_get.return_value = MagicMock(status_code=200, json=lambda: payload)

    assert _fetch_meta("https://example.com/meta.json") is None


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1.0", (1, 0, 0)),
        ("v0.7.0", (0, 7, 0)),
        ("0.7.0rc1", (0, 7, 0)),
        ("0.7.0.dev1", (0, 7, 0)),
        (" 2.1.4 ", (2, 1, 4)),
        ("1.2.3.4", (1, 2, 3, 4)),
        ("rc1", (0, 0, 0)),
        (None, (0, 0, 0)),
    ],
)
def test_parse_version_handles_short_and_prerelease_versions(text, expected):
    assert _parse_version(text) == expected


def test_prerelease_build_still_meets_an_older_minimum_version():
    with patch("maigret.db_updater.__version__", "0.7.0rc1"):
        assert _is_version_compatible({"min_maigret_version": "0.6.0"}) is True


def test_short_installed_version_meets_the_same_minimum():
    with patch("maigret.db_updater.__version__", "1.0"):
        assert _is_version_compatible({"min_maigret_version": "1.0.0"}) is True


@pytest.mark.parametrize("last_meta", [None, "x", [], {"updated_at": None}, {"updated_at": 5}])
def test_update_available_with_a_malformed_saved_meta(tmp_path, last_meta):
    cache = tmp_path / "data.json"
    cache.write_text("{}")
    with patch("maigret.db_updater.CACHED_DB_PATH", str(cache)):
        meta = {"updated_at": "2026-02-01T00:00:00Z"}
        assert _is_update_available(meta, {"last_meta": last_meta}) is True


@pytest.mark.parametrize("remote", [None, 5, ["2026"]])
def test_update_available_with_a_malformed_remote_date(tmp_path, remote):
    cache = tmp_path / "data.json"
    cache.write_text("{}")
    with patch("maigret.db_updater.CACHED_DB_PATH", str(cache)):
        state = {"last_meta": {"updated_at": "2026-01-01T00:00:00Z"}}
        assert _is_update_available({"updated_at": remote}, state) is False


@patch("maigret.db_updater.requests.get")
def test_download_accepts_uppercase_or_padded_sha256(mock_get, tmp_path):
    from maigret.db_updater import _download_and_verify

    payload = json.dumps({"sites": {}, "engines": {}, "tags": []}).encode()
    mock_get.return_value = MagicMock(status_code=200, content=payload)
    digest = hashlib.sha256(payload).hexdigest()
    cache = tmp_path / "data.json"

    with patch("maigret.db_updater.MAIGRET_HOME", str(tmp_path)), patch(
        "maigret.db_updater.CACHED_DB_PATH", str(cache)
    ):
        result = _download_and_verify("https://example.com/data.json", f" {digest.upper()}\n")

    assert result == str(cache)
    assert cache.read_bytes() == payload


@patch("maigret.db_updater.requests.get")
def test_download_still_rejects_a_wrong_sha256(mock_get, tmp_path):
    from maigret.db_updater import _download_and_verify

    payload = b'{"sites": {}, "engines": {}, "tags": []}'
    mock_get.return_value = MagicMock(status_code=200, content=payload)

    with patch("maigret.db_updater.MAIGRET_HOME", str(tmp_path)), patch(
        "maigret.db_updater.CACHED_DB_PATH", str(tmp_path / "data.json")
    ):
        assert _download_and_verify("https://example.com/data.json", "0" * 64) is None
