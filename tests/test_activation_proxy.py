"""Activation requests must take the same route as the profile checks.

Several ParsingActivator methods mint IP-bound tokens or cookies with their
own aiohttp session. They used to build ClientSession(trust_env=True) with
no knowledge of the scan's configured proxy, so the activation request went
direct (exposing the caller's address) or followed HTTP(S)_PROXY to a
different exit than the profile check that the tokens are minted for.
See issue #3323.
"""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from maigret import activation
from maigret.activation import ParsingActivator, _make_session
from maigret.checking import (
    PYTHON_SOCKS_TRANSPORT,
    CurlCffiChecker,
    SimpleAiohttpChecker,
    _activation_proxy,
    normalize_proxy_scheme,
)

PROXY = 'http://127.0.0.1:8080'


class _AsyncCM:
    def __init__(self, response):
        self._response = response

    async def __aenter__(self):
        return self._response

    async def __aexit__(self, *args):
        return False


class _FakeResponse:
    def __init__(self, json_payload=None, text_body='', cookies=None):
        self._json_payload = json_payload
        self._text_body = text_body
        self.cookies = cookies or {}

    async def json(self, content_type=None):
        return self._json_payload

    async def text(self):
        return self._text_body


class _FakeSession:
    """Records requests and answers with a fixed response."""

    def __init__(self, response):
        self._response = response

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    def get(self, url, **kwargs):
        return _AsyncCM(self._response)

    def post(self, url, **kwargs):
        return _AsyncCM(self._response)


def _capture_session(monkeypatch, response):
    """Replace activation._make_session; return the list of proxies seen."""
    seen = []

    def fake_make_session(proxy=None):
        seen.append(proxy)
        return _FakeSession(response)

    monkeypatch.setattr(activation, '_make_session', fake_make_session)
    return seen


def test_make_session_without_proxy_keeps_environment_routing(monkeypatch):
    made = Mock()
    monkeypatch.setattr(activation, 'ClientSession', made)
    _make_session(None)
    made.assert_called_once_with(trust_env=True)


def test_make_session_with_proxy_uses_connector_not_environment(monkeypatch):
    made = Mock()
    connector = Mock()
    from_url = Mock(return_value=connector)
    monkeypatch.setattr(activation, 'ClientSession', made)
    monkeypatch.setattr('aiohttp_socks.ProxyConnector.from_url', from_url)
    _make_session(PROXY)
    from_url.assert_called_once_with(PROXY)
    made.assert_called_once_with(connector=connector)


async def test_twitter_activation_uses_the_scan_proxy(monkeypatch):
    seen = _capture_session(monkeypatch, _FakeResponse({'guest_token': 'tok'}))
    site = SimpleNamespace(
        name='Twitter',
        headers={},
        activation={
            'url': 'https://api.x.com/1.1/guest/activate.json',
            'src': 'guest_token',
        },
    )
    await ParsingActivator.twitter(site, Mock(), proxy=PROXY, timeout=5)
    assert seen == [PROXY]
    assert site.headers['x-guest-token'] == 'tok'


async def test_vimeo_activation_uses_the_scan_proxy(monkeypatch):
    seen = _capture_session(monkeypatch, _FakeResponse({'jwt': 't'}))
    site = SimpleNamespace(
        name='Vimeo',
        headers={},
        activation={'url': 'https://vimeo.com/_next/viewer'},
    )
    await ParsingActivator.vimeo(site, Mock(), proxy=PROXY, timeout=5)
    assert seen == [PROXY]
    assert site.headers['Authorization'] == 'jwt t'


async def test_onlyfans_activation_uses_the_scan_proxy(monkeypatch):
    cookies = {'sess': SimpleNamespace(value='abc')}
    seen = _capture_session(monkeypatch, _FakeResponse(cookies=cookies))
    site = SimpleNamespace(
        name='OnlyFans',
        headers={'user-id': '0'},
        activation={
            'url': 'https://onlyfans.com/api2/v2/init',
            'static_param': 'sp',
            'checksum_indexes': [0, 1],
            'checksum_constant': 1,
            'format': '{}:{}:x',
            'src': 'sess',
        },
    )
    await ParsingActivator.onlyfans(
        site, Mock(), url='https://onlyfans.com/u', proxy=PROXY
    )
    assert seen == [PROXY]
    assert site.headers['cookie'] == 'sess=abc'


async def test_proton_activation_uses_the_scan_proxy(monkeypatch):
    seen = _capture_session(
        monkeypatch, _FakeResponse({'UID': 'u', 'AccessToken': 't'})
    )
    site = SimpleNamespace(
        name='Proton',
        headers={},
        activation={'url': 'https://mail.proton.me/api/auth/v4/sessions'},
    )
    await ParsingActivator.proton(site, Mock(), proxy=PROXY, timeout=5)
    assert seen == [PROXY]
    assert site.headers['x-pm-uid'] == 'u'
    assert site.headers['Authorization'] == 'Bearer t'


async def test_weibo_activation_uses_the_scan_proxy(monkeypatch):
    body = 'visitor_gray_callback({"data":{"sub":"s","subp":"p"}})'
    seen = _capture_session(monkeypatch, _FakeResponse(text_body=body))
    site = SimpleNamespace(
        name='Weibo',
        headers={},
        activation={'url': 'https://passport.weibo.com/visitor/genvisitor2'},
    )
    await ParsingActivator.weibo(site, Mock(), proxy=PROXY, timeout=5)
    assert seen == [PROXY]
    assert site.headers['Cookie'] == 'SUB=s; SUBP=p'


async def test_activators_without_proxy_keep_environment_routing(monkeypatch):
    seen = _capture_session(monkeypatch, _FakeResponse({'jwt': 't'}))
    site = SimpleNamespace(
        name='Vimeo',
        headers={},
        activation={'url': 'https://vimeo.com/_next/viewer'},
    )
    await ParsingActivator.vimeo(site, Mock(), timeout=5)
    assert seen == [None]


def test_activation_proxy_from_aiohttp_checker():
    checker = SimpleAiohttpChecker(logger=Mock(), proxy='socks5h://1.2.3.4:1080')
    # python_socks spelling already: passed through unchanged.
    assert _activation_proxy(checker) == 'socks5://1.2.3.4:1080'


def test_activation_proxy_from_curl_checker_is_translated():
    checker = CurlCffiChecker(logger=Mock(), proxy='socks5://1.2.3.4:1080')
    # Stored in libcurl spelling (socks5h); activation speaks python_socks.
    assert checker.proxy == 'socks5h://1.2.3.4:1080'
    assert _activation_proxy(checker) == 'socks5://1.2.3.4:1080'


def test_activation_proxy_round_trip_keeps_proxy_side_dns():
    raw = 'socks5h://1.2.3.4:1080'
    curl_stored = normalize_proxy_scheme(raw, 'libcurl')
    back = normalize_proxy_scheme(curl_stored, PYTHON_SOCKS_TRANSPORT)
    assert back == 'socks5://1.2.3.4:1080'  # python_socks resolves at the proxy


def test_activation_proxy_without_proxy_is_none():
    checker = SimpleAiohttpChecker(logger=Mock())
    assert _activation_proxy(checker) is None
    assert _activation_proxy(object()) is None


def test_activation_proxy_http_passthrough():
    checker = SimpleAiohttpChecker(logger=Mock(), proxy=PROXY)
    assert _activation_proxy(checker) == PROXY
