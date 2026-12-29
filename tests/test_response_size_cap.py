"""A response body is bounded, and a cut body is never read as an answer.

A site (or a redirect target) chooses the size of its response. Both transports
used to buffer it whole, so one oversized page set the memory ceiling for the
run. These tests drive real requests against a local server that sends more than
the cap, with the cap lowered so the fixtures stay small.
"""

import asyncio
import logging
import threading
import time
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
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/big")
            self.end_headers()
            return
        if self.path == "/drip":
            # Ten bytes every half second: a whole body never arrives, so only a
            # total budget can end this request.
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            try:
                for _ in range(40):
                    self.wfile.write(b"0123456789")
                    self.wfile.flush()
                    time.sleep(0.5)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return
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


def _aiohttp_check(url, logger, timeout=10):
    checker = SimpleAiohttpChecker(logger=logger)
    checker.prepare(url, headers={}, allow_redirects=True, timeout=timeout)
    return asyncio.run(checker.check())


def _curl_check(url, logger, timeout=10):
    checker = CurlCffiChecker(logger=logger)
    checker.prepare(url, headers={}, allow_redirects=True, timeout=timeout)
    return asyncio.run(checker.check())


@pytest.mark.parametrize("check", [_aiohttp_check, _curl_check])
def test_an_oversized_body_is_an_error_not_a_page(server, caplog, check):
    """The marker that decides the answer can sit past the cap, so a cut body
    has to come back as an error (the site reads as unknown) with no content."""
    caplog.set_level(logging.WARNING)
    body, status, error = check(server + "/big", logging.getLogger("t"))

    assert body is None
    assert error is not None
    assert "truncated" in str(error).lower() or "truncated" in caplog.text


@pytest.mark.parametrize("check", [_aiohttp_check, _curl_check])
def test_body_below_the_cap_is_unchanged(server, caplog, check):
    caplog.set_level(logging.WARNING)
    body, status, error = check(server + "/small", logging.getLogger("t"))

    assert status == 200
    assert error is None
    assert body == SMALL.decode()
    assert "truncated" not in caplog.text


@pytest.mark.parametrize("check", [_aiohttp_check, _curl_check])
def test_a_redirect_to_an_oversized_body_is_an_error_too(server, caplog, check):
    """The request asks for /redirect; the body that arrives comes from /big."""
    caplog.set_level(logging.WARNING)
    body, status, error = check(server + "/redirect", logging.getLogger("t"))

    assert body is None
    assert error is not None


def test_a_dripping_server_cannot_outlive_the_timeout(server):
    """stream=True drops libcurl's own total timeout, so the request and the
    body read have to share one budget: with timeout=1 this must give up in
    about a second, not run until the server is done."""
    started = time.monotonic()
    body, status, error = _curl_check(server + "/drip", logging.getLogger("t"), timeout=1)
    elapsed = time.monotonic() - started

    assert error is not None
    assert body is None
    assert elapsed < 5, elapsed
