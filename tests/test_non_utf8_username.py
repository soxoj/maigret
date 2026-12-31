"""A username that is not valid UTF-8 must be a usage error, not a silent miss.

On Linux a command-line argument or stdin can carry bytes that are not UTF-8.
Python hands them over as surrogate escapes, and such a name cannot be put in
a URL: every check failed with UnicodeEncodeError, the run printed "returned 0
accounts" and still exited 0.
"""

import os
import subprocess
import sys

import pytest

import maigret

pytestmark = pytest.mark.skipif(
    sys.platform == "win32" or not hasattr(os, "fsencode"),
    reason="argv and stdin only carry raw bytes on platforms that use surrogateescape",
)

PACKAGE_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(maigret.__file__)))
LATIN1_NAME = b"jos\xe9"


def run(tmp_path, args, stdin=None):
    # Pin the locale: under e.g. en_US.UTF-8 stdin decodes strictly, so the
    # invalid line fails earlier with "can't read input file". PYTHONIOENCODING
    # would override the locale's stdin error handler, so drop it.
    env = dict(os.environ, PYTHONPATH=PACKAGE_PARENT, LC_ALL="C.UTF-8")
    env.pop("PYTHONIOENCODING", None)
    return subprocess.run(
        [os.fsencode(sys.executable), b"-m", b"maigret"]
        + args
        + [b"--site", b"GitHub", b"--no-autoupdate", b"--no-color", b"--no-progressbar"],
        input=stdin,
        cwd=tmp_path,
        env=env,
        capture_output=True,
        timeout=60,
    )


def test_argument_that_is_not_utf8_is_a_usage_error(tmp_path):
    proc = run(tmp_path, [LATIN1_NAME])

    assert proc.returncode == 2
    assert b"is not valid UTF-8" in proc.stderr
    assert b"UnicodeEncodeError" not in proc.stderr
    assert b"returned 0 accounts" not in proc.stdout


def test_stdin_line_that_is_not_utf8_is_a_usage_error(tmp_path):
    proc = run(tmp_path, [b"--input-file", b"-"], stdin=b"alice\n" + LATIN1_NAME + b"\n")

    assert proc.returncode == 2
    assert b"is not valid UTF-8" in proc.stderr
    assert b"UnicodeEncodeError" not in proc.stderr


def test_utf8_argument_with_accents_is_still_searched(tmp_path):
    proc = run(tmp_path, ["josé".encode("utf-8")])

    assert proc.returncode == 0
    assert b"is not valid UTF-8" not in proc.stderr
    assert "Search by username josé".encode("utf-8") in proc.stdout


def test_utf8_stdin_with_accents_is_still_searched(tmp_path):
    proc = run(
        tmp_path,
        [b"--input-file", b"-"],
        stdin=b"alice\n" + "josé\n".encode("utf-8"),
    )

    assert proc.returncode == 0
    assert b"is not valid UTF-8" not in proc.stderr
    assert "Search by username josé".encode("utf-8") in proc.stdout
