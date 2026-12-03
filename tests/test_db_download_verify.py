"""_download_and_verify: hash, structure and status checks for DB downloads."""

import hashlib
import json

import maigret.db_updater as db_updater


class _Response:
    def __init__(self, status_code=200, content=b""):
        self.status_code = status_code
        self.content = content


def _patch_get(monkeypatch, response):
    monkeypatch.setattr(db_updater.requests, "get", lambda *a, **kw: response)


def _good_db_bytes():
    return json.dumps({"sites": {}, "engines": {}, "tags": []}).encode()


def test_hash_match_writes_the_cache(monkeypatch, tmp_path):
    content = _good_db_bytes()
    _patch_get(monkeypatch, _Response(200, content))
    monkeypatch.setattr(db_updater, "MAIGRET_HOME", str(tmp_path))
    cached = str(tmp_path / "cached.json")
    monkeypatch.setattr(db_updater, "CACHED_DB_PATH", cached)

    result = db_updater._download_and_verify(
        "https://example.com/data.json", hashlib.sha256(content).hexdigest()
    )
    assert result == cached
    assert open(cached, "rb").read() == content


def test_hash_mismatch_rejects_the_download(monkeypatch, tmp_path, capsys):
    _patch_get(monkeypatch, _Response(200, _good_db_bytes()))
    monkeypatch.setattr(db_updater, "MAIGRET_HOME", str(tmp_path))
    monkeypatch.setattr(db_updater, "CACHED_DB_PATH", str(tmp_path / "cached.json"))

    result = db_updater._download_and_verify(
        "https://example.com/data.json", "0" * 64
    )
    assert result is None
    assert "SHA-256 mismatch" in capsys.readouterr().out


def test_wrong_structure_rejects_the_download(monkeypatch, tmp_path, capsys):
    content = json.dumps({"sites": {}}).encode()
    _patch_get(monkeypatch, _Response(200, content))
    monkeypatch.setattr(db_updater, "MAIGRET_HOME", str(tmp_path))
    monkeypatch.setattr(db_updater, "CACHED_DB_PATH", str(tmp_path / "cached.json"))

    result = db_updater._download_and_verify(
        "https://example.com/data.json", hashlib.sha256(content).hexdigest()
    )
    assert result is None
    assert "invalid database structure" in capsys.readouterr().out


def test_non_200_returns_none(monkeypatch, tmp_path):
    _patch_get(monkeypatch, _Response(503))
    monkeypatch.setattr(db_updater, "MAIGRET_HOME", str(tmp_path))
    monkeypatch.setattr(db_updater, "CACHED_DB_PATH", str(tmp_path / "cached.json"))
    assert db_updater._download_and_verify("https://example.com/data.json", "x") is None


def test_request_failure_returns_none(monkeypatch, tmp_path):
    def boom(*a, **kw):
        raise db_updater.requests.ConnectionError("refused")
    monkeypatch.setattr(db_updater.requests, "get", boom)
    monkeypatch.setattr(db_updater, "MAIGRET_HOME", str(tmp_path))
    monkeypatch.setattr(db_updater, "CACHED_DB_PATH", str(tmp_path / "cached.json"))
    assert db_updater._download_and_verify("https://example.com/data.json", "x") is None


def test_rejected_download_leaves_no_temp_file(monkeypatch, tmp_path):
    _patch_get(monkeypatch, _Response(200, _good_db_bytes()))
    monkeypatch.setattr(db_updater, "MAIGRET_HOME", str(tmp_path))
    monkeypatch.setattr(db_updater, "CACHED_DB_PATH", str(tmp_path / "cached.json"))

    db_updater._download_and_verify("https://example.com/data.json", "0" * 64)
    leftovers = [p for p in tmp_path.iterdir() if p.name != "cached.json"]
    assert leftovers == []
