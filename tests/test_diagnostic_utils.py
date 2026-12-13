"""The diagnostic scripts in utils/ must cope with what real sites send."""

import asyncio
import http.server
import importlib.util
import pathlib
import threading

import pytest

UTILS = pathlib.Path(__file__).resolve().parent.parent / "utils"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, UTILS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def server():
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/big-header":
                body = b"profile"
                self.send_response(200)
                self.send_header(
                    "Content-Security-Policy", "default-src 'self' " + "a" * 12000
                )
            else:
                # Latin-1 byte with a UTF-8 charset label: invalid UTF-8
                body = b"<title>Caf\xe9</title>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    httpd.server_close()


def _check_top_n(base, path):
    module = _load("check_top_n")
    return asyncio.run(module.check_url(base + path, module.DEFAULT_HEADERS))


def _site_check(base, path):
    module = _load("site_check")
    return asyncio.run(module.check_url_aiohttp(base + path, module.DEFAULT_HEADERS))


@pytest.mark.parametrize("probe", [_check_top_n, _site_check])
def test_oversized_response_header_is_not_an_error(server, probe):
    result = probe(server, "/big-header")
    assert result["error"] is None
    assert result["status"] == 200


@pytest.mark.parametrize("probe", [_check_top_n, _site_check])
def test_undecodable_body_is_still_read(server, probe):
    result = probe(server, "/latin1")
    assert result["error"] is None
    assert "Caf" in result["content"]
