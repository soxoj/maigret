"""Web routes: CSRF rejection, live-scan permutation, /api/sites speed."""
import asyncio
import queue
import time

import pytest

from maigret.sites import MaigretDatabase, MaigretSite
from maigret.web import app as web


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setitem(web.app.config, "TESTING", False)
    monkeypatch.setitem(
        web.app.config, "SETTINGS_FILE", str(tmp_path / "settings.json")
    )
    c = web.app.test_client()
    c.get("/")  # starts the session and its CSRF token
    return c


def test_non_ascii_csrf_form_token_is_rejected_with_400(client):
    response = client.post("/settings", data={"csrf_token": "tok\u00e9n"})
    assert response.status_code == 400
    assert response.get_json() == {"error": "Missing or invalid CSRF token"}


def test_non_ascii_csrf_header_token_is_rejected_with_400(client):
    response = client.post("/settings", headers={"X-CSRF-Token": "\u00e9"})
    assert response.status_code == 400


def test_valid_csrf_token_still_accepted(client):
    with client.session_transaction() as sess:
        token = sess["csrf_token"]
    response = client.post("/settings", data={"csrf_token": token})
    assert response.status_code == 302


def _run_stream(monkeypatch, usernames, options):
    searched = []

    async def fake_search(username, opts, query_notify=None):
        searched.append(username)
        return {}

    monkeypatch.setattr(web, "maigret_search", fake_search)
    job = {"queue": queue.Queue(), "cancelled": False, "loop": None, "task": None}
    results = asyncio.run(web._stream_search(job, usernames, options))
    return searched, results


def test_live_scan_expands_permutations_when_enabled(monkeypatch):
    searched, results = _run_stream(
        monkeypatch, ["alice", "bob"], {"permute": True}
    )
    assert searched[:2] == ["alice", "bob"]
    assert len(searched) > 2
    assert len(searched) == len(set(searched))
    assert [r[0] for r in results] == searched


def test_live_scan_searches_only_the_given_names_when_permute_is_off(monkeypatch):
    searched, _ = _run_stream(monkeypatch, ["alice", "bob"], {"permute": False})
    assert searched == ["alice", "bob"]


def test_live_scan_does_not_permute_a_single_username(monkeypatch):
    searched, _ = _run_stream(monkeypatch, ["alice"], {"permute": True})
    assert searched == ["alice"]


def test_api_sites_is_not_quadratic_and_lists_names_and_urls(client, monkeypatch):
    db = MaigretDatabase()
    for i in range(30000):
        db.sites.append(
            MaigretSite(
                f"Site{i}",
                {"url": f"https://s{i}.example/{{username}}", "urlMain": f"https://s{i}.example"},
            )
        )
    monkeypatch.setattr(
        MaigretDatabase, "load_from_path", lambda self, path, proxy=None: db
    )
    started = time.monotonic()
    response = client.get("/api/sites")
    elapsed = time.monotonic() - started
    sites = response.get_json()["sites"]
    assert len(sites) == 60000
    assert "Site7" in sites and "https://s7.example" in sites
    assert elapsed < 3, f"/api/sites took {elapsed:.1f}s for 30000 sites"
