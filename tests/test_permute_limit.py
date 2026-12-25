"""--permute over many usernames must fail fast instead of building millions of variants."""

import logging

import pytest

from maigret.permutator import Permute


@pytest.mark.asyncio
async def test_cli_rejects_too_many_permute_usernames(tmp_path, monkeypatch, capsys):
    from maigret import db_updater
    from maigret import maigret as cli

    def unexpected_database_load(*args, **kwargs):
        pytest.fail('too many --permute usernames reached database resolution')

    monkeypatch.setattr(db_updater, 'resolve_db_path', unexpected_database_load)
    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    names = [f'name{i}' for i in range(Permute.MAX_ELEMENTS + 1)]
    monkeypatch.setattr('sys.argv', ['maigret', '--permute', *names, '--no-color'])
    with pytest.raises(SystemExit) as exc:
        await cli.main()
    assert exc.value.code == 2
    assert '--permute accepts at most' in capsys.readouterr().err
