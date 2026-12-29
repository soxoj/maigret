"""--parse must not let a requests error escape as a traceback."""

import logging
from unittest.mock import Mock

import pytest
import requests


@pytest.mark.parametrize(
    'parse_url',
    [
        'not a url',
        'example.com',
        'http://127.0.0.1:1/',
    ],
)
@pytest.mark.asyncio
async def test_cli_rejects_unfetchable_parse_url(parse_url, tmp_path, monkeypatch, capsys):
    """A malformed or unreachable --parse URL must exit 2 with a one-line error.

    ``extract_ids_from_page()`` calls ``socid_extractor.parse()``, which goes
    through ``requests``; ``InvalidURL`` / ``MissingSchema`` / ``ConnectionError``
    used to escape ``main()`` as a 20-frame traceback instead of the
    ``can't read ...`` style message the other URL and path options print.
    """
    from maigret import maigret as cli

    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        'sys.argv',
        ['maigret', '--parse', parse_url, '--no-color'],
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 2
    assert f"can't parse page {parse_url}" in capsys.readouterr().err


@pytest.mark.asyncio
async def test_cli_parse_url_goes_through_proxy(tmp_path, monkeypatch):
    """--proxy must cover the --parse fetch: it is the first request of the run."""
    from maigret import maigret as cli

    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    get = Mock(side_effect=requests.exceptions.ConnectionError('refused'))
    monkeypatch.setattr(requests, 'get', get)
    monkeypatch.setattr(
        'sys.argv',
        [
            'maigret',
            '--parse',
            'https://example.com/alice',
            '--proxy',
            'socks5://127.0.0.1:1080',
            '--no-color',
        ],
    )

    with pytest.raises(SystemExit):
        await cli.main()

    get.assert_called_once()
    assert get.call_args.kwargs['proxies'] == {
        'http': 'socks5h://127.0.0.1:1080',
        'https': 'socks5h://127.0.0.1:1080',
    }


def test_extract_ids_from_page_sends_mutations_through_proxy(monkeypatch):
    import socid_extractor
    from maigret import maigret as cli

    monkeypatch.setattr(
        socid_extractor,
        'mutate_url',
        lambda url: [('https://api.example.com/u/alice', {'X-Api': '1'})],
    )
    get = Mock(return_value=Mock(text='<html></html>'))
    monkeypatch.setattr(requests, 'get', get)

    cli.extract_ids_from_page(
        'https://example.com/alice', Mock(), proxy='http://127.0.0.1:8080'
    )

    assert [call.args[0] for call in get.call_args_list] == [
        'https://example.com/alice',
        'https://api.example.com/u/alice',
    ]
    for call in get.call_args_list:
        assert call.kwargs['proxies']['https'] == 'http://127.0.0.1:8080'
        assert call.kwargs['headers']['User-Agent']
    assert get.call_args.kwargs['headers']['X-Api'] == '1'


def test_extract_ids_from_page_uses_socid_extractor_without_proxy(monkeypatch):
    from maigret import maigret as cli

    parse = Mock(return_value=('<html></html>', 200))
    get = Mock()
    monkeypatch.setattr(cli, 'parse', parse)
    monkeypatch.setattr(requests, 'get', get)

    cli.extract_ids_from_page('https://example.com/alice', Mock())

    assert parse.call_args_list[0].args == ('https://example.com/alice',)
    get.assert_not_called()


def test_proxied_fetch_sends_a_user_agent_without_socid_extractor_headers(monkeypatch):
    from maigret import maigret as cli

    get = Mock(return_value=Mock(text='<html></html>'))
    monkeypatch.setattr(cli, 'HEADERS', {})
    monkeypatch.setattr(requests, 'get', get)

    cli.extract_ids_from_page(
        'https://example.com/alice', Mock(), proxy='http://127.0.0.1:8080'
    )

    assert get.call_args_list[0].kwargs['headers']['User-Agent']
