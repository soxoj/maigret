import asyncio
import socket
from types import SimpleNamespace

import pytest

from maigret.gateways import gateway_error, preflight_gateways, proxy_endpoint
from maigret.maigret import setup_arguments_parser
from maigret.settings import Settings


def _closed_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def _sites(*protocols):
    return {f'site{i}': SimpleNamespace(protocol=p) for i, p in enumerate(protocols)}


@pytest.mark.parametrize(
    'url,expected',
    [
        ('socks5://127.0.0.1:9050', ('127.0.0.1', 9050)),
        ('socks5h://localhost', ('localhost', 1080)),
        ('http://127.0.0.1:4444', ('127.0.0.1', 4444)),
        ('socks5://[::1]:9150', ('::1', 9150)),
        ('nonsense', None),
        ('socks5://:9050', None),
    ],
)
def test_proxy_endpoint(url, expected):
    assert proxy_endpoint(url) == expected


@pytest.mark.asyncio
async def test_gateway_error_reachable_and_not():
    server = await asyncio.start_server(lambda r, w: w.close(), '127.0.0.1', 0)
    port = server.sockets[0].getsockname()[1]
    try:
        assert await gateway_error(f'socks5://127.0.0.1:{port}') is None
    finally:
        server.close()
        await server.wait_closed()
    assert await gateway_error(f'socks5://127.0.0.1:{port}') is not None
    assert await gateway_error('nonsense') == 'invalid proxy URL'


@pytest.mark.asyncio
async def test_preflight_drops_unreachable_gateway_and_warns_once():
    warnings = []
    cache = {}
    dead = f'socks5://127.0.0.1:{_closed_port()}'
    sites = _sites('tor', 'tor', '')
    tor, i2p = await preflight_gateways(
        sites, dead, 'http://127.0.0.1:1', warnings.append, cache=cache
    )
    assert tor is None
    # I2P is not needed by these sites, so it is left alone and not probed
    assert i2p == 'http://127.0.0.1:1'
    assert len(warnings) == 1
    assert 'Tor gateway' in warnings[0] and '2 tor site(s)' in warnings[0]

    # a second username reuses the cached result without warning again
    tor, _ = await preflight_gateways(sites, dead, None, warnings.append, cache=cache)
    assert tor is None
    assert len(warnings) == 1


@pytest.mark.asyncio
async def test_preflight_keeps_reachable_gateway():
    server = await asyncio.start_server(lambda r, w: w.close(), '127.0.0.1', 0)
    port = server.sockets[0].getsockname()[1]
    warnings = []
    try:
        url = f'socks5://127.0.0.1:{port}'
        tor, _ = await preflight_gateways(_sites('tor'), url, None, warnings.append)
    finally:
        server.close()
        await server.wait_closed()
    assert tor == url
    assert warnings == []


@pytest.mark.asyncio
async def test_preflight_ignores_clearweb_only_runs():
    warnings = []
    dead = f'socks5://127.0.0.1:{_closed_port()}'
    tor, i2p = await preflight_gateways(_sites('', ''), dead, dead, warnings.append)
    assert (tor, i2p) == (dead, dead)
    assert warnings == []


def test_darknet_flag_is_parsed():
    settings = Settings()
    settings.load()
    parser = setup_arguments_parser(settings)
    assert parser.parse_args(['user', '--darknet']).darknet is True
    assert parser.parse_args(['user']).darknet is False
