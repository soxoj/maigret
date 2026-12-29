"""Running the CLI without a terminal: cron, Docker, CI, an agent driving it.

Every question the CLI asks assumes a person at a terminal. With stdin
redirected there is nobody to answer, and the run used to die on the first
question with an EOFError traceback - after the work was already done and with
its result thrown away.

Regression tests for #3722.
"""

import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        username = parse_qs(urlparse(self.path).query).get("u", [""])[0]
        if username == "taken":
            code, body = 200, b"<html>profile</html>"
        else:
            code, body = 404, b"<html>404</html>"
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def site_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def write_db(path, base):
    """Two sites that both fail a self-check: one claims a free name, one
    declares a taken name free."""

    def site(claimed, unclaimed):
        return {
            "checkType": "status_code",
            "url": f"{base}/p?u={{username}}",
            "urlMain": f"{base}/",
            "usernameClaimed": claimed,
            "usernameUnclaimed": unclaimed,
        }

    db = {
        "engines": {},
        "sites": {
            "ClaimsAFreeName": site("free_name", "free_name"),
            "CallsATakenNameFree": site("taken", "taken"),
        },
    }
    path.write_text(json.dumps(db), encoding="utf-8")
    return path


def run_cli(args, cwd):
    """Run the CLI the way a script does: no terminal on stdin."""
    return subprocess.run(
        [sys.executable, "-m", "maigret", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=120,
        stdin=subprocess.DEVNULL,
    )


def self_check_args(db_path):
    return [
        "--db", str(db_path),
        "--self-check",
        "--auto-disable",
        "-a",
        "--no-progressbar",
        "--no-color",
    ]


def test_self_check_without_a_terminal_keeps_its_result(tmp_path, site_server):
    db_path = write_db(tmp_path / "db.json", site_server)

    result = run_cli(self_check_args(db_path), tmp_path)

    assert result.returncode == 0, result.stderr
    assert "Not saving the self-check result" in result.stdout
    assert "Traceback" not in result.stderr
    # the failing sites are still reported, the database is left alone
    assert "Disabled site" in result.stdout
    assert "disabled" not in json.loads(db_path.read_text())


def test_yes_saves_the_self_check_result(tmp_path, site_server):
    db_path = write_db(tmp_path / "db.json", site_server)

    result = run_cli(self_check_args(db_path) + ["-y"], tmp_path)

    assert result.returncode == 0, result.stderr
    assert "Database was successfully updated." in result.stdout
    sites = json.loads(db_path.read_text())["sites"]
    assert sites["ClaimsAFreeName"]["disabled"] is True


def test_submit_without_a_terminal_explains_itself(tmp_path, site_server):
    db_path = write_db(tmp_path / "db.json", site_server)

    result = run_cli(
        ["--db", str(db_path), "--submit", f"{site_server}/p?u={{username}}",
         "--no-progressbar", "--no-color"],
        tmp_path,
    )

    assert result.returncode == 2
    assert "stdin is not a terminal" in result.stdout
    assert "Traceback" not in result.stderr


CRASHING_ENTRYPOINT = """
import runpy, sys

import maigret.maigret as maigret_module


async def boom():
    raise ValueError("boom")


maigret_module.main = boom
sys.argv = ["maigret", "user"] + sys.argv[1:]
runpy.run_module("maigret", run_name="__main__")
"""


def run_entrypoint(extra_args, cwd):
    return subprocess.run(
        [sys.executable, "-c", CRASHING_ENTRYPOINT, *extra_args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_module_entrypoint_reports_a_crash_like_the_console_script(tmp_path):
    """`python -m maigret` is the documented way to run from a checkout; it has
    to end with the same one-line message the `maigret` script prints."""
    result = run_entrypoint([], tmp_path)

    assert result.returncode == 1
    assert "crashed: ValueError: boom" in result.stdout
    assert "https://github.com/soxoj/maigret/issues/new" in result.stdout
    assert "Traceback" not in result.stdout + result.stderr


def test_module_entrypoint_keeps_the_traceback_with_debug(tmp_path):
    result = run_entrypoint(["-d"], tmp_path)

    assert result.returncode != 0
    assert "Traceback" in result.stderr
    assert "crashed" not in result.stdout
