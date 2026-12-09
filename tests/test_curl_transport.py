import asyncio
import logging
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from maigret.checking import CurlCffiChecker


class _Handler(BaseHTTPRequestHandler):
    seen: list = []

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.seen.append(('GET', self.path))
        time.sleep(2)

    def do_POST(self):
        length = int(self.headers.get('Content-Length', 0))
        self.seen.append(
            ('POST', self.headers.get('Content-Type'), self.rfile.read(length))
        )
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'ok')


@pytest.fixture
def server():
    _Handler.seen = []
    srv = ThreadingHTTPServer(('127.0.0.1', 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{srv.server_address[1]}', _Handler.seen
    srv.shutdown()


def _check(url, **kwargs):
    checker = CurlCffiChecker(logger=logging.getLogger('t'))
    checker.prepare(url=url, **kwargs)
    return asyncio.run(checker.check())


def test_curl_timeout_is_a_timeout_and_is_not_repeated(server):
    base, seen = server
    _, status, error = _check(base + '/slow', headers={}, timeout=0.5, method='get')
    assert status == 0
    assert error.type == 'Request timeout'
    assert len(seen) == 1


def test_curl_form_payload_is_sent_urlencoded(server):
    base, seen = server
    _check(
        base + '/p',
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
        timeout=3,
        method='post',
        payload={'user': 'bob'},
    )
    assert seen == [('POST', 'application/x-www-form-urlencoded', b'user=bob')]


def test_curl_json_payload_is_still_sent_as_json(server):
    base, seen = server
    _check(
        base + '/p',
        headers={'Content-Type': 'application/json'},
        timeout=3,
        method='post',
        payload={'user': 'bob'},
    )
    assert seen[0][2] == b'{"user":"bob"}'
