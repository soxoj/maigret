"""An invocation with nothing to check must fail, not report success."""

import logging

import pytest


@pytest.fixture(autouse=True)
def _restore_maigret_logger_level():
    """main() sets the maigret logger level; put it back for the next test."""
    logger = logging.getLogger('maigret')
    level = logger.level
    yield
    logger.setLevel(level)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'argv',
    [
        ['maigret', '   ', '--no-color'],
        ['maigret', '', '--no-color'],
    ],
)
async def test_no_usable_username_is_a_usage_error(argv, tmp_path, monkeypatch, capsys):
    from maigret import maigret as cli

    def unexpected_search(*args, **kwargs):
        pytest.fail('an empty target list reached a site search')

    monkeypatch.setattr(cli, 'maigret', unexpected_search)
    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr('sys.argv', argv + ['--no-autoupdate', '--no-progressbar'])

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 2
    assert 'no usernames to check' in capsys.readouterr().err


@pytest.mark.asyncio
async def test_empty_input_file_is_a_usage_error(tmp_path, monkeypatch, capsys):
    from maigret import maigret as cli

    empty = tmp_path / 'empty.txt'
    empty.write_text('   \n\n', encoding='utf-8')

    def unexpected_search(*args, **kwargs):
        pytest.fail('an empty --input-file reached a site search')

    monkeypatch.setattr(cli, 'maigret', unexpected_search)
    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        'sys.argv',
        [
            'maigret',
            '--input-file',
            str(empty),
            '--no-color',
            '--no-autoupdate',
            '--no-progressbar',
        ],
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 2
    assert 'no usernames to check' in capsys.readouterr().err


@pytest.mark.asyncio
async def test_dash_still_exits_zero_without_a_search(tmp_path, monkeypatch, capsys):
    from maigret import maigret as cli

    def unexpected_search(*args, **kwargs):
        pytest.fail("'-' reached a site search")

    monkeypatch.setattr(cli, 'maigret', unexpected_search)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        'sys.argv', ['maigret', '-', '--no-color', '--no-autoupdate', '--no-progressbar']
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 0
