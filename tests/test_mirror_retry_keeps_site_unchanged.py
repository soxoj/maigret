"""A retry through a mirror must not rewrite the shared site object."""
import logging
import random
from unittest.mock import Mock

from maigret.checking import make_site_result
from maigret.sites import MaigretSite


def _site():
    return MaigretSite(
        'Example',
        {
            'urlMain': 'https://example.test/',
            'url': '{urlMain}u/{username}',
            'urlProbe': '{urlMain}api/{username}',
            'mirrors': ['https://mirror-a.test/', 'https://mirror-b.test/'],
        },
    )


def _make(site, retry, monkeypatch):
    monkeypatch.setattr(random, 'choice', lambda seq: seq[-1])
    checker = Mock()
    options = {
        'id_type': 'username',
        'parsing': False,
        'timeout': 1,
        'forced': False,
        'checkers': {'': lambda: checker},
    }
    result = make_site_result(
        site, 'alice', options, logging.getLogger(__name__), retry=retry
    )
    return result, checker.prepare.call_args.kwargs['url']


def test_retry_requests_the_mirror_but_leaves_url_main_alone(monkeypatch):
    site = _site()
    result, probe = _make(site, retry=1, monkeypatch=monkeypatch)
    assert result['url_user'] == 'https://mirror-b.test/u/alice'
    assert probe == 'https://mirror-b.test/api/alice'
    assert site.url_main == 'https://example.test/'
    assert site.json['urlMain'] == 'https://example.test/'


def test_first_attempt_after_a_retry_goes_to_the_main_url(monkeypatch):
    site = _site()
    _make(site, retry=2, monkeypatch=monkeypatch)
    result, probe = _make(site, retry=0, monkeypatch=monkeypatch)
    assert result['url_user'] == 'https://example.test/u/alice'
    assert probe == 'https://example.test/api/alice'
