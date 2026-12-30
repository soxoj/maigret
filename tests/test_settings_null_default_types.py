"""Settings options shipped as null must be type-checked like the others.

proxy_url and cookie_jar_file are null in the bundled settings file, so the
loader had no type to compare them with and took any value as given. A
proxy_url that is a number or a boolean, or a cookie_jar_file that is true, a
float, a list or an object, then ended the run in a traceback.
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
    "data, key",
    [
        ({"proxy_url": 5}, "proxy_url"),
        ({"proxy_url": 1.5}, "proxy_url"),
        ({"proxy_url": True}, "proxy_url"),
        ({"proxy_url": False}, "proxy_url"),
        ({"proxy_url": ["socks5://127.0.0.1:1080"]}, "proxy_url"),
        ({"proxy_url": {"url": "socks5://127.0.0.1:1080"}}, "proxy_url"),
        ({"cookie_jar_file": True}, "cookie_jar_file"),
        ({"cookie_jar_file": 1.5}, "cookie_jar_file"),
        ({"cookie_jar_file": ["cookies.txt"]}, "cookie_jar_file"),
        ({"cookie_jar_file": {"file": "cookies.txt"}}, "cookie_jar_file"),
    ],
)
def test_unusable_null_default_option_is_rejected(tmp_path, data, key):
    settings, loaded, message = load(tmp_path, data)

    assert loaded is False
    assert isinstance(message, ValueError)
    assert "settings.json" in str(message)
    assert f"\x27{key}\x27" in str(message)
    assert "must be a string" in str(message)


@pytest.mark.parametrize(
    "data",
    [
        {"proxy_url": None},
        {"proxy_url": "socks5://127.0.0.1:1080"},
        {"cookie_jar_file": None},
        {"cookie_jar_file": "cookies.txt"},
        # false has always switched the cookie file off
        {"cookie_jar_file": False},
    ],
)
def test_usable_null_default_option_still_loads(tmp_path, data):
    settings, loaded, message = load(tmp_path, data)

    assert loaded is True, message
    key, value = next(iter(data.items()))
    assert settings.json.get(key) == value


def test_cli_reports_the_settings_file_instead_of_crashing(tmp_path):
    # The settings paths are fixed at import, so run a separate process from a
    # directory whose settings.json holds the bad value.
    import os
    import subprocess
    import sys

    import maigret

    package_parent = os.path.dirname(os.path.dirname(os.path.abspath(maigret.__file__)))
    env = dict(os.environ, PYTHONPATH=package_parent)
    for data in (
        {"proxy_url": 5},
        {"proxy_url": False},
        {"cookie_jar_file": ["cookies.txt"]},
    ):
        (tmp_path / "settings.json").write_text(json.dumps(data), encoding="utf-8")
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "maigret",
                "alice",
                "--site",
                "GitHub",
                "--no-autoupdate",
                "--no-color",
            ],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert proc.returncode == 3, (data, proc.returncode, proc.stderr)
        assert "settings.json" in proc.stderr
        assert "must be a string" in proc.stderr
        assert "Traceback" not in proc.stderr
