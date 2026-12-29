"""An unusable reports directory must be named before the search starts."""

import logging
import os

import pytest


def _run_cli(folder, tmp_path, monkeypatch):
    from maigret import maigret as cli

    def unexpected_search(*args, **kwargs):
        pytest.fail('an unusable reports directory reached a site search')

    monkeypatch.setattr(cli, 'maigret', unexpected_search)
    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        'sys.argv',
        [
            'maigret',
            'alice',
            '--site',
            'GitHub',
            '--no-color',
            '--no-autoupdate',
            '--no-progressbar',
            '--folder',
            str(folder),
            # a report is what needs the folder, so these cases ask for one
            '--json',
            'simple',
        ],
    )
    return cli


@pytest.mark.asyncio
async def test_a_file_in_the_way_is_named(tmp_path, monkeypatch, capsys):
    blocked = tmp_path / 'reports'
    blocked.write_text('not a directory', encoding='utf-8')

    cli = _run_cli(blocked, tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as exc:
        await cli.main()

    captured = capsys.readouterr()
    assert exc.value.code == 2
    assert 'a file with that name is in the way, not a directory' in captured.out
    assert 'File exists' not in captured.out


@pytest.mark.skipif(
    not hasattr(os, 'geteuid') or os.geteuid() == 0,
    reason='needs POSIX permissions, and root can write anyway',
)
@pytest.mark.asyncio
async def test_a_read_only_directory_is_named_before_the_search(
    tmp_path, monkeypatch, capsys
):
    reports = tmp_path / 'reports'
    reports.mkdir()
    reports.chmod(0o555)
    try:
        cli = _run_cli(reports, tmp_path, monkeypatch)
        with pytest.raises(SystemExit) as exc:
            await cli.main()
    finally:
        reports.chmod(0o755)

    captured = capsys.readouterr()
    assert exc.value.code == 2
    assert 'it is not writable' in captured.out
    assert 'Traceback' not in captured.err


@pytest.mark.skipif(
    not hasattr(os, 'geteuid') or os.geteuid() == 0,
    reason='needs POSIX permissions, and root can write anyway',
)
@pytest.mark.asyncio
async def test_stats_does_not_need_a_writable_reports_dir(
    tmp_path, monkeypatch, capsys
):
    # A run that writes no report has no use for the folder, so a read-only
    # reports/ must not turn it into a failure.
    from maigret import maigret as cli

    def unexpected_search(*args, **kwargs):
        pytest.fail('--stats reached a site search')

    monkeypatch.setattr(cli, 'maigret', unexpected_search)
    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    reports = tmp_path / 'reports'
    reports.mkdir()
    reports.chmod(0o555)
    try:
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(
            'sys.argv',
            [
                'maigret',
                '--stats',
                '--no-color',
                '--no-autoupdate',
                '--no-progressbar',
                '--folder',
                str(reports),
            ],
        )
        with pytest.raises(SystemExit) as exc:
            await cli.main()
    finally:
        reports.chmod(0o755)

    captured = capsys.readouterr()
    assert exc.value.code == 0
    assert 'it is not writable' not in captured.out
    assert 'Traceback' not in captured.err
