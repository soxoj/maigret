"""Tests for the rank sources of utils.update_site_data (no network calls)."""

import requests

import utils.update_site_data as update_site_data


class _FakeResponse:
    def __init__(self, lines=(), status=200, breaks=False):
        self.lines = lines
        self.status_code = status
        self.breaks = breaks

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def iter_lines(self, chunk_size=512):
        yield from self.lines
        if self.breaks:
            raise requests.ConnectionError("Read timed out.")


def _fake_get(monkeypatch, response):
    calls = []

    def get(url, **kwargs):
        calls.append(kwargs)
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(update_site_data.requests, "get", get)
    return calls


CSV_LINES = [b"NetAPI_Rank,Domain", b"1,google.com", b"533,Letras.mus.br", b""]


def test_fetch_netapi_top1m_parses_rank_and_domain(monkeypatch):
    _fake_get(monkeypatch, _FakeResponse(CSV_LINES))

    ranks = update_site_data.fetch_netapi_top1m()

    assert ranks == {"google.com": 1, "letras.mus.br": 533}


def test_fetch_netapi_top1m_sets_a_timeout(monkeypatch):
    calls = _fake_get(monkeypatch, _FakeResponse(CSV_LINES))

    update_site_data.fetch_netapi_top1m()

    assert calls[0]["timeout"] > 0


def test_fetch_netapi_top1m_returns_empty_on_http_error(monkeypatch):
    _fake_get(monkeypatch, _FakeResponse(status=503))

    assert update_site_data.fetch_netapi_top1m() == {}


def test_fetch_netapi_top1m_returns_empty_on_connect_timeout(monkeypatch):
    _fake_get(monkeypatch, requests.ConnectTimeout("timed out"))

    assert update_site_data.fetch_netapi_top1m() == {}


def test_fetch_netapi_top1m_drops_a_partial_download(monkeypatch):
    _fake_get(monkeypatch, _FakeResponse(CSV_LINES, breaks=True))

    assert update_site_data.fetch_netapi_top1m() == {}
