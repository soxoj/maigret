"""A response body is bounded, whatever length the site sends.

A site (or a redirect target) chooses the size of its response. Both transports
used to buffer it whole, so one oversized page set the memory ceiling for the
run. These tests drive real requests against a local server that sends more than
the cap, with the cap lowered so the fixtures stay small.
"""

import asyncio
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from maigret import checking
from maigret.checking import CurlCffiChecker, SimpleAiohttpChecker

CAP = 64 * 1024
BIG = 256 * 1024
SMALL = b"<html><body>alice</body></html>"


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        body = b"y" * BIG if self.path == "/big" else SMALL
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture(autouse=True)
def small_cap(monkeypatch):
    monkeypatch.setattr(checking, "MAX_RESPONSE_BYTES", CAP, raising=False)


def _aiohttp_check(url, logger):
    checker = SimpleAiohttpChecker(logger=logger)
    checker.prepare(url, headers={}, allow_redirects=True, timeout=10)
    return asyncio.run(checker.check())


def _curl_check(url, logger):
    checker = CurlCffiChecker(logger=logger)
    checker.prepare(url, headers={}, allow_redirects=True, timeout=10)
    return asyncio.run(checker.check())


@pytest.mark.parametrize("check", [_aiohttp_check, _curl_check])
def test_oversized_body_is_cut_at_the_cap(server, caplog, check):
    caplog.set_level(logging.WARNING)
    body, status, error = check(server + "/big", logging.getLogger("t"))

    assert status == 200
    assert error is None
    assert body is not None
    # Exactly the cap, not the whole body: the rest was never buffered.
    assert len(body) == CAP
    assert "truncated" in caplog.text


@pytest.mark.parametrize("check", [_aiohttp_check, _curl_check])
def test_body_below_the_cap_is_unchanged(server, caplog, check):
    caplog.set_level(logging.WARNING)
    body, status, error = check(server + "/small", logging.getLogger("t"))

    assert status == 200
    assert error is None
    assert body == SMALL.decode()
    assert "truncated" not in caplog.text


@pytest.mark.parametrize("check", [_aiohttp_check, _curl_check])
def test_redirect_target_body_is_bounded_too(server, caplog, check):
    """A redirect is followed to a body the first site chose; it is capped."""
    caplog.set_level(logging.WARNING)
    body, status, error = check(server + "/big", logging.getLogger("t"))
    assert len(body) == CAP
