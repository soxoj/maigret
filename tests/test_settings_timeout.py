"""A timeout from a settings file must be checked like --timeout.

argparse only runs the ``--timeout`` type check on a default when that default
is a string, so a timeout written as a JSON number in a settings file was used
as it was. With `"timeout": -5` every site came back as "Request failed" and
the run still exited 0; with `"timeout": null` the run ended in a traceback.
"""

import logging

import pytest


async def run_cli(monkeypatch, tmp_path, timeout, extra_argv=()):
    from maigret import db_updater
    from maigret import maigret as cli

    reached = []

    def database_load(*args, **kwargs):
        reached.append(True)
        raise RuntimeError('stop after argument checks')

    monkeypatch.setattr(db_updater, 'resolve_db_path', database_load)
    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    original_load = cli.Settings.load

    def load(settings):
        result = original_load(settings)
        settings.timeout = timeout
        return result

    monkeypatch.setattr(cli.Settings, 'load', load)
    monkeypatch.setattr('sys.argv', ['maigret', 'alice', '--no-color', *extra_argv])
    return cli, reached


@pytest.mark.parametrize(
    'timeout, message',
    [
        (-5, "Timeout '-5' must be greater than 0.0s."),
        (-0.5, "Timeout '-0.5' must be greater than 0.0s."),
        (0, "Timeout '0' must be greater than 0.0s."),
        (float('-inf'), "Timeout '-inf' must be a finite number."),
        (float('inf'), "Timeout 'inf' must be a finite number."),
        (float('nan'), "Timeout 'nan' must be a finite number."),
        (None, "Timeout 'None' must be a number."),
    ],
)
@pytest.mark.asyncio
async def test_cli_rejects_invalid_timeout_from_settings(
    timeout, message, tmp_path, monkeypatch, capsys
):
    cli, reached = await run_cli(monkeypatch, tmp_path, timeout)
    with pytest.raises(SystemExit) as exc:
        await cli.main()
    assert exc.value.code == 2
    assert message in capsys.readouterr().err
    assert not reached


@pytest.mark.parametrize('timeout', [30, 0.5, '30'])
@pytest.mark.asyncio
async def test_cli_keeps_valid_timeout_from_settings(timeout, tmp_path, monkeypatch):
    cli, reached = await run_cli(monkeypatch, tmp_path, timeout)
    with pytest.raises(RuntimeError, match='stop after argument checks'):
        await cli.main()
    assert reached


@pytest.mark.asyncio
async def test_cli_timeout_flag_overrides_invalid_settings_timeout(
    tmp_path, monkeypatch
):
    cli, reached = await run_cli(
        monkeypatch, tmp_path, -5, extra_argv=('--timeout', '10')
    )
    with pytest.raises(RuntimeError, match='stop after argument checks'):
        await cli.main()
    assert reached
