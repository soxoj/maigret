"""Web reports must not live in a shared temporary directory.

Reads the default in a fresh interpreter: the web test fixtures point
REPORTS_FOLDER at a tmp dir and leave it there, so the in-process value
depends on which tests already ran.
"""

import os
import subprocess
import sys
import tempfile


def _default_reports_folder():
    out = subprocess.run(
        [
            sys.executable,
            "-c",
            "from maigret.web.app import app; print(app.config['REPORTS_FOLDER'])",
        ],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    assert out.returncode == 0, f"stdout={out.stdout!r} stderr={out.stderr!r}"
    return os.path.abspath(out.stdout.strip())


def test_reports_folder_is_not_in_the_system_temp_dir():
    folder = _default_reports_folder()
    temp_root = os.path.abspath(tempfile.gettempdir())
    assert folder != temp_root
    assert not folder.startswith(temp_root + os.sep)


def test_reports_folder_lives_with_the_rest_of_maigret_data():
    from maigret.db_updater import MAIGRET_HOME

    folder = _default_reports_folder()
    assert folder == os.path.join(os.path.abspath(MAIGRET_HOME), "reports")
