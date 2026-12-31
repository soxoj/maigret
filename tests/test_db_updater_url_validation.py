"""URL and redirect SSRF validation tests for maigret.db_updater (#3992)."""

import hashlib
import http.server
import json
import socket
import threading
from unittest.mock import MagicMock, patch

import pytest

from maigret import db_updater
from maigret.db_updater import (
    _download_and_verify,
    _fetch_meta,
    _validate_update_url,
    force_update,
)

DB_BYTES = json.dumps({"sites": {}, "engines": {}, "tags": []}).encode("utf-8")
DB_SHA = hashlib.sha256(DB_BYTES).hexdigest()


def _mock_response(status_code=200, content=b"{}", headers=None):
    resp = MagicMock()
    resp.status_code = status_code
    resp.content = content
    resp.headers = headers or {}
    if content:
        try:
            resp.json.return_value = json.loads(content)
        except Exception:
            pass
    return resp


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "   ",
        "http://raw.githubusercontent.com/soxoj/maigret/main/maigret/resources/db_meta.json",
        "file:///etc/passwd",
        "ftp://example.com/db_meta.json",
        "gopher://127.0.0.1:80/",
        "https:///no-host",
        "https://localhost/meta.json",
        "https://sub.localhost/meta.json",
        "https://127.0.0.1/meta.json",
        "https://127.0.0.2:8443/meta.json",
        "https://[::1]/meta.json",
        "https://[::ffff:127.0.0.1]/meta.json",
        "https://10.0.0.1/meta.json",
        "https://172.16.0.1/meta.json",
        "https://192.168.1.1/meta.json",
        "https://169.254.169.254/latest/meta-data/",
        "https://[fe80::1]/meta.json",
        "https://100.64.0.1/meta.json",
        "https://0.0.0.0/meta.json",
        "https://224.0.0.1/meta.json",
    ],
)
def test_validate_update_url_rejects_unsafe_targets(bad_url):
    assert _validate_update_url(bad_url) is not None


@patch("maigret.db_updater.requests.get")
@pytest.mark.parametrize(
    "bad_url",
    [
        "http://127.0.0.1:8080/meta.json",
        "file:///etc/passwd",
        "https://169.254.169.254/latest/meta-data/",
        "https://10.0.0.1/meta.json",
        "https://[::1]/meta.json",
    ],
)
def test_fetch_meta_refuses_unsafe_url_without_request(mock_get, bad_url):
    assert _fetch_meta(bad_url) is None
    mock_get.assert_not_called()


@patch("maigret.db_updater.requests.get")
@pytest.mark.parametrize(
    "bad_url",
    [
        "http://127.0.0.1:8080/data.json",
        "file:///etc/passwd",
        "https://169.254.169.254/data.json",
        "https://192.168.1.10/data.json",
        "https://localhost/data.json",
    ],
)
def test_download_and_verify_refuses_unsafe_url_without_request(
    mock_get, bad_url, tmp_path, monkeypatch
):
    monkeypatch.setattr(db_updater, "MAIGRET_HOME", str(tmp_path))
    monkeypatch.setattr(db_updater, "CACHED_DB_PATH", str(tmp_path / "data.json"))
    assert _download_and_verify(bad_url, DB_SHA) is None
    mock_get.assert_not_called()
    assert not (tmp_path / "data.json").exists()


@patch("maigret.db_updater.requests.get")
@patch("maigret.db_updater.socket.getaddrinfo")
def test_dns_resolving_to_private_ip_is_refused(mock_getaddrinfo, mock_get):
    mock_getaddrinfo.return_value = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0)),
    ]
    assert _fetch_meta("https://rebind.example/meta.json") is None
    mock_get.assert_not_called()


@patch("maigret.db_updater.requests.get")
@patch("maigret.db_updater.socket.getaddrinfo")
@pytest.mark.parametrize(
    "redirect_target",
    [
        "http://127.0.0.1/internal",
        "https://169.254.169.254/latest/meta-data/",
        "file:///etc/passwd",
        "http://public.example/downgraded.json",
    ],
)
def test_redirect_to_unsafe_target_is_blocked(mock_getaddrinfo, mock_get, redirect_target):
    mock_getaddrinfo.return_value = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0)),
    ]
    mock_get.return_value = _mock_response(
        status_code=302,
        content=b"",
        headers={"Location": redirect_target},
    )
    assert _fetch_meta("https://mirror.example/meta.json") is None
    assert mock_get.call_count == 1
    assert mock_get.call_args.kwargs["allow_redirects"] is False


@patch("maigret.db_updater.requests.get")
@patch("maigret.db_updater.socket.getaddrinfo")
def test_redirect_to_public_https_succeeds(mock_getaddrinfo, mock_get, tmp_path, monkeypatch):
    monkeypatch.setattr(db_updater, "MAIGRET_HOME", str(tmp_path))
    monkeypatch.setattr(db_updater, "CACHED_DB_PATH", str(tmp_path / "data.json"))
    mock_getaddrinfo.return_value = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0)),
    ]
    mock_get.side_effect = [
        _mock_response(status_code=302, content=b"", headers={"Location": "/v2/data.json"}),
        _mock_response(status_code=200, content=DB_BYTES),
    ]
    result = _download_and_verify("https://mirror.example/data.json", DB_SHA)
    assert result == str(tmp_path / "data.json")
    assert mock_get.call_count == 2
    assert mock_get.call_args_list[1].args[0] == "https://mirror.example/v2/data.json"


@patch("maigret.db_updater.requests.get")
@patch("maigret.db_updater.socket.getaddrinfo")
def test_excessive_redirects_are_rejected(mock_getaddrinfo, mock_get):
    mock_getaddrinfo.return_value = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0)),
    ]
    mock_get.return_value = _mock_response(
        status_code=302,
        content=b"",
        headers={"Location": "https://mirror.example/loop"},
    )
    assert _fetch_meta("https://mirror.example/start") is None
    assert mock_get.call_count == db_updater._MAX_REDIRECTS + 1


def test_force_update_makes_zero_hits_to_loopback_http_server(tmp_path, monkeypatch):
    hits = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *args):
            pass

    httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    port = httpd.server_port
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        monkeypatch.setattr(db_updater, "MAIGRET_HOME", str(tmp_path))
        monkeypatch.setattr(db_updater, "CACHED_DB_PATH", str(tmp_path / "data.json"))
        monkeypatch.setattr(db_updater, "STATE_PATH", str(tmp_path / "state.json"))
        assert force_update(meta_url=f"http://127.0.0.1:{port}/meta.json", color=False) is False
        assert hits == []
        assert not (tmp_path / "data.json").exists()
    finally:
        httpd.shutdown()
        httpd.server_close()
