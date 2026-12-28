"""A database download that fails says why it failed.

`_download_and_verify()` turns every failure into `None`, and the caller prints
one generic "download failed" line. An exception on the way - a dropped
connection, a read-only or full MAIGRET_HOME - printed nothing at all, so the
only evidence a user had was a database that never updated.
"""

import hashlib
import json

import pytest
import requests

from maigret import db_updater
from maigret.db_updater import _download_and_verify

DB = {"sites": {}, "engines": {}, "tags": []}


def payload():
    content = json.dumps(DB).encode("utf-8")
    return content, hashlib.sha256(content).hexdigest()


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(db_updater, "MAIGRET_HOME", str(tmp_path))
    monkeypatch.setattr(db_updater, "CACHED_DB_PATH", str(tmp_path / "cache.json"))
    return tmp_path


class Response:
    def __init__(self, content):
        self.content = content
        self.status_code = 200


def test_a_connection_error_names_the_failure(home, monkeypatch, capsys):
    def boom(*a, **kw):
        raise requests.ConnectionError("connection reset by peer")

    monkeypatch.setattr(db_updater.requests, "get", boom)

    content, sha = payload()
    assert _download_and_verify("https://example.invalid/db.json", sha) is None
    out = capsys.readouterr().out
    assert "connection reset by peer" in out


def test_a_failed_write_names_the_failure(home, monkeypatch, capsys):
    content, sha = payload()
    monkeypatch.setattr(db_updater.requests, "get", lambda *a, **kw: Response(content))

    def no_space(*a, **kw):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(db_updater.os, "replace", no_space)

    assert _download_and_verify("https://example.invalid/db.json", sha) is None
    out = capsys.readouterr().out
    assert "No space left on device" in out


def test_a_sha_mismatch_still_names_its_reason(home, monkeypatch, capsys):
    content, _sha = payload()
    monkeypatch.setattr(db_updater.requests, "get", lambda *a, **kw: Response(content))

    assert _download_and_verify("https://example.invalid/db.json", "0" * 64) is None
    out = capsys.readouterr().out
    assert "SHA-256" in out
