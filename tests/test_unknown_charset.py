import asyncio
import http.server
import logging
import threading

from maigret.checking import SimpleAiohttpChecker


def _serve(content_type):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = "profile of Zoë".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def _fetch(content_type, **prepare_kwargs):
    server = _serve(content_type)
    try:
        checker = SimpleAiohttpChecker(logger=logging.getLogger("test"))
        checker.prepare(f"http://127.0.0.1:{server.server_port}/", **prepare_kwargs)
        return asyncio.run(checker.check())
    finally:
        server.shutdown()
        server.server_close()


def test_unknown_response_charset_falls_back_to_utf8():
    text, status, error = _fetch("text/html; charset=not-a-charset")
    assert error is None
    assert status == 200
    assert text == "profile of Zoë"


def test_known_response_charset_is_still_used():
    text, status, error = _fetch("text/html; charset=latin-1")
    assert error is None
    assert status == 200
    assert text == "profile of ZoÃ«"


def test_unknown_encoding_option_falls_back_to_utf8():
    text, status, error = _fetch("text/html", encoding="not-a-charset")
    assert error is None
    assert status == 200
    assert text == "profile of Zoë"
