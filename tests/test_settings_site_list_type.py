"""scan_sites_list from a settings file must be a list of site names.

--site takes scan_sites_list as its default, and argparse appends to that
default. A string or an object there ended the run in an AttributeError
traceback, and a list holding something other than a string did the same
later, when the site names were compared.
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


@pytest.mark.parametrize(
    "value",
    ["GitHub", {"GitHub": True}, [5], ["GitHub", None], [["GitHub"]]],
)
def test_unusable_site_list_is_rejected(tmp_path, value):
    settings, loaded, message = load(tmp_path, {"scan_sites_list": value})

    assert loaded is False
    assert isinstance(message, ValueError)
    assert "'scan_sites_list'" in str(message)


@pytest.mark.parametrize(
    "value",
    [[], ["GitHub"], ["GitHub", "Reddit"], None],
)
def test_usable_site_list_still_loads(tmp_path, value):
    settings, loaded, message = load(tmp_path, {"scan_sites_list": value})

    assert loaded is True, message
    assert settings.scan_sites_list == value
