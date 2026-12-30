"""--cookies-jar-file must not escape as a traceback when the path cannot be read."""

import logging

import pytest


@pytest.mark.parametrize('cookie_path', ['/nope/cookies.txt', '/tmp'])
@pytest.mark.asyncio
async def test_cli_rejects_unreadable_cookie_file(cookie_path, tmp_path, monkeypatch, capsys):
    """A missing or non-regular --cookies-jar-file must exit 2 with a one-line error.

    ``import_aiohttp_cookies()`` used to let ``FileNotFoundError`` /
    ``IsADirectoryError`` escape from ``MozillaCookieJar.load()``, so a typo in
    the flag produced a 20-frame traceback instead of the ``can't read ...``
    message the other file-path options already print.
    """
    from maigret import maigret as cli

    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        'sys.argv',
        ['maigret', 'alice', '--cookies-jar-file', cookie_path, '--no-color'],
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 2
    assert f"can't read cookie file: {cookie_path}" in capsys.readouterr().err


@pytest.mark.asyncio
async def test_cli_rejects_cookie_file_in_wrong_format(tmp_path, monkeypatch, capsys):
    """A file that is not in Netscape format used to raise LoadError from deep
    inside the search; it is now reported before anything is scanned."""
    from maigret import maigret as cli

    cookie_path = tmp_path / 'cookies.txt'
    cookie_path.write_text('{"name": "value"}\n')
    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        'sys.argv',
        ['maigret', 'alice', '--cookies-jar-file', str(cookie_path), '--no-color'],
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert f"can't read cookie file: {cookie_path}" in err
    assert 'Netscape' in err


@pytest.mark.asyncio
async def test_cli_rejects_a_binary_cookie_file(tmp_path, monkeypatch, capsys):
    """A binary file makes the cookie parser raise UnicodeDecodeError, which is
    a ValueError: `except OSError` missed it and the run ended in a traceback."""
    from maigret import maigret as cli

    cookie_path = tmp_path / 'cookies.bin'
    cookie_path.write_bytes(b'\xff\xfe\x00\x01binary\x00')
    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        'sys.argv',
        ['maigret', 'alice', '--cookies-jar-file', str(cookie_path), '--no-color'],
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 2
    assert f"can't read cookie file: {cookie_path}" in capsys.readouterr().err
