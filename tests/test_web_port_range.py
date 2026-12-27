"""An out-of-range --web port must be rejected, not crash or rebind."""

import logging
import sys
from unittest import mock

import pytest

from maigret import maigret as maigret_module
from maigret.settings import SETTINGS_FILES_PATHS, Settings


async def _run_web(cli_args, monkeypatch, settings_port=None):
    real_load = Settings.load

    def load_bundled(self, paths=None):
        result = real_load(self, SETTINGS_FILES_PATHS[:1])
        if settings_port is not None:
            self.web_interface_port = settings_port
        return result

    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    with mock.patch.object(Settings, 'load', load_bundled), mock.patch.object(
        sys, 'argv', ['maigret', '--no-autoupdate', *cli_args]
    ), mock.patch('maigret.web.app.app.run') as run:
        await maigret_module.main()
    return run


@pytest.mark.parametrize('port', ['-1', '65536', '70000'])
async def test_web_rejects_out_of_range_port(port, monkeypatch, capsys):
    with mock.patch('maigret.web.app.app.run') as run:
        with pytest.raises(SystemExit) as exc:
            await _run_web(['--web', port], monkeypatch)
    assert exc.value.code == 2
    assert '--web port must be between 1 and 65535' in capsys.readouterr().err
    run.assert_not_called()


async def test_web_rejects_out_of_range_settings_port(monkeypatch, capsys):
    with pytest.raises(SystemExit) as exc:
        await _run_web(['--web'], monkeypatch, settings_port=-1)
    assert exc.value.code == 2
    assert '--web port must be between 1 and 65535' in capsys.readouterr().err


@pytest.mark.parametrize('port', ['1', '8080', '65535'])
async def test_web_accepts_valid_port(port, monkeypatch):
    run = await _run_web(['--web', port], monkeypatch)
    assert run.call_args.kwargs['port'] == int(port)
