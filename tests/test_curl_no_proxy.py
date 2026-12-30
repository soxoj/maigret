"""An explicit --proxy must win over NO_PROXY for curl_cffi sites.

libcurl applies NO_PROXY itself, per host, before it looks at the proxy a
session was given. A scan started with --proxy therefore still sent every
tls_fingerprint site whose host matched NO_PROXY direct, from the caller's
address, while the rest of the scan used the proxy. See issue #3323.
"""

import asyncio
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from maigret.checking import CurlCffiChecker


class _ProxyHandler(BaseHTTPRequestHandler):
    seen: list = []

    def log_message(self, *args):
        pass

    def do_GET(self):
        # A plain HTTP proxy receives the absolute URL of the target.
        type(self).seen.append(self.path)
        self.send_response(200)
        self.send_header('Content-Length', '2')
        self.end_headers()
        self.wfile.write(b'ok')


@pytest.fixture
def proxy():
    _ProxyHandler.seen = []
    srv = ThreadingHTTPServer(('127.0.0.1', 0), _ProxyHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{srv.server_address[1]}', _ProxyHandler.seen
    srv.shutdown()


def test_curl_proxy_is_not_bypassed_by_no_proxy(proxy, monkeypatch):
    proxy_url, seen = proxy
    monkeypatch.setenv('NO_PROXY', '127.0.0.1')

    checker = CurlCffiChecker(logger=logging.getLogger('t'), proxy=proxy_url)
    # Nothing listens on port 9, so a request that bypassed the proxy would
    # fail to connect instead of reaching it.
    checker.prepare(
        url='http://127.0.0.1:9/user', headers={}, timeout=5, method='get'
    )
    text, status, error = asyncio.run(checker.check())

    assert seen == ['http://127.0.0.1:9/user'], 'the request must go through the proxy'
    assert status == 200
    assert error is None
    assert text == 'ok'
