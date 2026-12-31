"""Web reports stay readable by the user who ran the scan.

The reports directory is served without authentication, so it must not be a
fixed path under a shared /tmp where another local user can list it, read every
report, or pre-create the path as a symlink.
"""

import os
import stat

from maigret.web import app as web_app_module


def _mode(path):
    return stat.S_IMODE(os.stat(path).st_mode)


def test_default_reports_folder_is_per_user():
    folder = web_app_module.default_reports_folder()
    assert folder.startswith(os.path.expanduser("~"))
    assert not folder.startswith("/tmp/")


def test_reports_folder_is_owner_only(tmp_path, monkeypatch):
    target = tmp_path / "reports"
    monkeypatch.setitem(web_app_module.app.config, "REPORTS_FOLDER", str(target))

    created = web_app_module.ensure_reports_folder()

    assert created == str(target)
    assert _mode(created) == 0o700


def test_existing_looser_reports_folder_is_tightened(tmp_path, monkeypatch):
    """A directory left behind by an older run must not stay world-readable."""
    target = tmp_path / "reports"
    target.mkdir(mode=0o755)
    os.chmod(target, 0o755)
    monkeypatch.setitem(web_app_module.app.config, "REPORTS_FOLDER", str(target))

    web_app_module.ensure_reports_folder()

    assert _mode(target) == 0o700
