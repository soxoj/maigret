"""A negative --top-sites budget must be rejected instead of widening the scan.

``MaigretDatabase.ranked_sites_dict`` slices the ranked list with ``[:top]``,
so a negative value silently keeps every site but the last ``|top|`` ones:
``--top-sites=-5`` scans 16576 of the 16606 bundled sites instead of failing.
"""

import logging

import pytest


@pytest.mark.parametrize('top_sites', ['-1', '-5', '-500'])
@pytest.mark.asyncio
async def test_cli_rejects_negative_top_sites(top_sites, tmp_path, monkeypatch, capsys):
    from maigret import db_updater
    from maigret import maigret as cli

    def unexpected_database_load(*args, **kwargs):
        pytest.fail('invalid --top-sites budget reached database resolution')

    monkeypatch.setattr(db_updater, 'resolve_db_path', unexpected_database_load)
    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        'sys.argv', ['maigret', 'alice', f'--top-sites={top_sites}', '--no-color']
    )
    with pytest.raises(SystemExit) as exc:
        await cli.main()
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert '--top-sites must be zero or greater' in output.err
    assert 'Using sites database:' not in output.out


@pytest.mark.parametrize('top_sites', ['0', '1', '500'])
@pytest.mark.asyncio
async def test_cli_accepts_nonnegative_top_sites(top_sites, tmp_path, monkeypatch):
    from maigret import db_updater
    from maigret import maigret as cli

    def reached_database_load(*args, **kwargs):
        raise RuntimeError('reached database resolution')

    monkeypatch.setattr(db_updater, 'resolve_db_path', reached_database_load)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        'sys.argv', ['maigret', 'alice', f'--top-sites={top_sites}', '--no-color']
    )
    with pytest.raises(RuntimeError, match='reached database resolution'):
        await cli.main()
