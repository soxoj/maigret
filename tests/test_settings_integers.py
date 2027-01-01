"""Integer settings options must reject floats, booleans, strings, and null.

Previously all numeric options shared a generic 'number' check that allowed
floats, booleans, numeric strings, and null. Non-integer values in
settings.json crashed Maigret with a TypeError (in range(), slicing, or
argparse comparisons) or caused an infinite retry loop.
"""

import json
import logging

import pytest

from maigret.settings import SETTINGS_FILES_PATHS, Settings

BUNDLED = SETTINGS_FILES_PATHS[0]

INTEGER_OPTIONS = (
    'retries_count',
    'max_connections',
    'top_sites_count',
    'web_interface_port',
    'autoupdate_check_interval_hours',
)


def load(tmp_path, data):
    filename = tmp_path / 'settings.json'
    filename.write_text(json.dumps(data), encoding='utf-8')
    settings = Settings()
    loaded, message = settings.load([BUNDLED, str(filename)])
    return settings, loaded, message


@pytest.mark.parametrize('key', INTEGER_OPTIONS)
@pytest.mark.parametrize('value', [1.5, 10.0, None, True, False, '5', '1.5', 'abc', [], {}])
def test_non_integer_value_is_rejected_for_integer_option(tmp_path, key, value):
    _, loaded, message = load(tmp_path, {key: value})

    assert loaded is False
    assert isinstance(message, ValueError)
    assert 'settings.json' in str(message)
    assert f"'{key}'" in str(message)
    assert 'an integer' in str(message)


@pytest.mark.parametrize(
    'data',
    [
        {'retries_count': 0},
        {'retries_count': 3},
        {'max_connections': 50},
        {'top_sites_count': 0},
        {'top_sites_count': 1000},
        {'web_interface_port': 8080},
        {'autoupdate_check_interval_hours': 12},
    ],
)
def test_valid_integer_values_still_load(tmp_path, data, capsys):
    settings, loaded, message = load(tmp_path, data)

    assert loaded is True, message
    key, value = next(iter(data.items()))
    assert settings.json.get(key) == value
    assert capsys.readouterr().err == ''


@pytest.mark.parametrize(
    'attr, option, bad_value',
    [
        ('retries_count', '--retries', 1.5),
        ('retries_count', '--retries', None),
        ('retries_count', '--retries', True),
        ('max_connections', '--max-connections', 10.5),
        ('max_connections', '--max-connections', None),
        ('max_connections', '--max-connections', False),
        ('top_sites_count', '--top-sites', 500.5),
        ('top_sites_count', '--top-sites', None),
        ('top_sites_count', '--top-sites', True),
    ],
)
@pytest.mark.asyncio
async def test_cli_rejects_non_integer_settings_without_type_error(
    attr, option, bad_value, tmp_path, monkeypatch, capsys
):
    from maigret import db_updater
    from maigret import maigret as cli

    def unexpected_db_load(*args, **kwargs):
        pytest.fail(f'invalid {option} reached database resolution')

    monkeypatch.setattr(db_updater, 'resolve_db_path', unexpected_db_load)
    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    original_load = cli.Settings.load

    def patched_load(settings):
        result = original_load(settings)
        setattr(settings, attr, bad_value)
        return result

    monkeypatch.setattr(cli.Settings, 'load', patched_load)
    monkeypatch.setattr('sys.argv', ['maigret', 'alice', '--no-color'])
    with pytest.raises(SystemExit) as exc:
        await cli.main()
    assert exc.value.code == 2
    assert f'{option} must be an integer' in capsys.readouterr().err


@pytest.mark.parametrize('bad_port', [5000.5, True, False])
@pytest.mark.asyncio
async def test_cli_rejects_non_integer_web_port_from_settings(
    bad_port, monkeypatch, capsys
):
    from unittest import mock

    from maigret import maigret as cli

    real_load = Settings.load

    def load_bundled(self, paths=None):
        result = real_load(self, SETTINGS_FILES_PATHS[:1])
        self.web_interface_port = bad_port
        return result

    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    with mock.patch.object(Settings, 'load', load_bundled), mock.patch(
        'sys.argv', ['maigret', '--no-autoupdate', '--web']
    ), mock.patch('maigret.web.app.app.run') as run:
        with pytest.raises(SystemExit) as exc:
            await cli.main()
    assert exc.value.code == 2
    assert '--web port must be an integer' in capsys.readouterr().err
    run.assert_not_called()


@pytest.mark.parametrize('bad_port', [5000.5, None, '5000', True, False])
def test_cli_exits_3_for_non_integer_web_port_in_settings_file(bad_port, tmp_path):
    import os
    import subprocess
    import sys

    import maigret

    (tmp_path / 'settings.json').write_text(
        json.dumps({'web_interface_port': bad_port}), encoding='utf-8'
    )
    package_parent = os.path.dirname(os.path.dirname(os.path.abspath(maigret.__file__)))
    env = dict(os.environ, PYTHONPATH=package_parent)
    proc = subprocess.run(
        [sys.executable, '-m', 'maigret', '--no-autoupdate', '--web'],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 3, (bad_port, proc.returncode, proc.stderr)
    assert 'settings.json' in proc.stderr
    assert "'web_interface_port'" in proc.stderr
    assert 'must be an integer' in proc.stderr
    assert 'Traceback' not in proc.stderr


@pytest.mark.parametrize('bad_retries', [1.5, True, False, None, '1'])
@pytest.mark.asyncio
async def test_checking_api_rejects_non_integer_retries(bad_retries):
    from maigret import checking

    with pytest.raises(ValueError, match='integer'):
        await checking.maigret(
            'alice',
            {},
            logging.getLogger(__name__),
            retries=bad_retries,
        )
