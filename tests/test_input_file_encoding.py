"""An --input-file that is not UTF-8 must be a usage error, not a crash."""

import logging

import pytest


@pytest.fixture(autouse=True)
def _restore_maigret_logger_level():
    logger = logging.getLogger('maigret')
    level = logger.level
    yield
    logger.setLevel(level)


async def _run(monkeypatch, tmp_path, path):
    from maigret import maigret as cli

    def unexpected_search(*args, **kwargs):
        pytest.fail('an unreadable --input-file reached a site search')

    monkeypatch.setattr(cli, 'maigret', unexpected_search)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        'sys.argv',
        [
            'maigret',
            '--input-file',
            str(path),
            '--no-color',
            '--no-autoupdate',
            '--no-progressbar',
        ],
    )
    with pytest.raises(SystemExit) as exc:
        await cli.main()
    return exc.value.code


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'content',
    [
        'jos\xe9\n'.encode('latin-1'),  # a name saved as Latin-1
        'alice\n'.encode('utf-16'),  # Notepad "Unicode" (UTF-16 with BOM)
        b'\xff\xfe\x00',
    ],
)
async def test_input_file_that_is_not_utf8_is_a_usage_error(
    content, tmp_path, monkeypatch, capsys
):
    names = tmp_path / 'names.txt'
    names.write_bytes(content)

    code = await _run(monkeypatch, tmp_path, names)

    assert code == 2
    err = capsys.readouterr().err
    assert f"can't read input file: {names}" in err
    assert 'utf-8' in err


@pytest.mark.asyncio
async def test_utf8_input_file_with_accents_still_reads(tmp_path, monkeypatch):
    from maigret.utils import read_input_file

    names = tmp_path / 'names.txt'
    names.write_bytes('jos\u00e9\n'.encode('utf-8'))
    assert read_input_file(str(names), ('username',)) == [('jos\u00e9', None)]
