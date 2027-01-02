"""reports_path: false in a settings file must be rejected, not crash.

A string option set to false is normally left alone, because false switches
some options off. The reports folder is different: it is joined with the
current directory, so false ended the run in a TypeError traceback.
"""

import json

import pytest

from maigret.settings import SETTINGS_FILES_PATHS, Settings

BUNDLED = SETTINGS_FILES_PATHS[0]


def load(tmp_path, data):
    filename = tmp_path / "settings.json"
    filename.write_text(json.dumps(data), encoding="utf-8")
    settings = Settings()
    loaded, message = settings.load([BUNDLED, str(filename)])
    return settings, loaded, message


def test_reports_path_false_is_rejected(tmp_path):
    settings, loaded, message = load(tmp_path, {"reports_path": False})

    assert loaded is False
    assert isinstance(message, ValueError)
    assert "'reports_path'" in str(message)
    assert "must be a string" in str(message)


@pytest.mark.parametrize("value", ["reports", "out/reports", None])
def test_usable_reports_path_still_loads(tmp_path, value):
    settings, loaded, message = load(tmp_path, {"reports_path": value})

    assert loaded is True, message
    assert settings.reports_path == value


def test_other_string_option_set_to_false_still_loads(tmp_path):
    settings, loaded, message = load(tmp_path, {"report_sorting": False})

    assert loaded is True, message
