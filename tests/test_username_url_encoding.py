"""Usernames go into site URLs as one path segment, never as extra segments (#459)."""
import logging
from unittest.mock import Mock

import pytest

from maigret.checking import make_site_result
from maigret.sites import MaigretSite
from maigret.utils import decode_percent_username, is_plausible_username, quote_username


@pytest.mark.parametrize(
    "name, expected",
    [
        ("alice", "alice"),
        ("foo/bar", "foo%2Fbar"),
        ("../torvalds", "..%2Ftorvalds"),
        ("..", "%2E%2E"),
        (".", "%2E"),
        ("a.b", "a.b"),
        ("a b", "a%20b"),
        ("a?x=1#y", "a%3Fx%3D1%23y"),
        ("Александр", "%D0%90%D0%BB%D0%B5%D0%BA%D1%81%D0%B0%D0%BD%D0%B4%D1%80"),
    ],
)
def test_quote_username_is_a_single_segment(name, expected):
    assert quote_username(name) == expected


@pytest.mark.parametrize(
    "name, expected",
    [
        ("%D0%90%D0%BB%D0%B5%D0%BA%D1%81%D0%B0%D0%BD%D0%B4%D1%80", "Александр"),
        ("alice%20smith", "alice smith"),
        ("alice", "alice"),
        ("100%", "100%"),            # lone percent sign: not an escape
        ("a%2", "a%2"),
        ("50%off", "50%off"),        # "%of" is not a hex escape
        ("%FF%FE", "%FF%FE"),        # not UTF-8: left as typed
        ("%20", "%20"),              # would decode to blank
    ],
)
def test_decode_percent_username(name, expected):
    assert decode_percent_username(name) == expected


@pytest.mark.parametrize("name", [".", "..", "...", "a/b", "a\\b"])
def test_dot_and_separator_values_are_not_plausible_usernames(name):
    assert not is_plausible_username(name)


def _request_url(url_template, name, **site_extra):
    site = MaigretSite(
        'Example', {'urlMain': 'https://example.test', 'url': url_template, **site_extra}
    )
    checker = Mock()
    options = {
        'id_type': 'username',
        'parsing': False,
        'timeout': 1,
        'forced': False,
        'checkers': {'': lambda: checker},
    }
    result = make_site_result(site, name, options, logging.getLogger(__name__))
    return result['url_user'], checker.prepare.call_args.kwargs['url']


def test_slash_in_username_cannot_reach_another_path():
    shown, probed = _request_url('{urlMain}/{username}', 'foo/bar')
    assert shown == probed == 'https://example.test/foo%2Fbar'


def test_dot_segment_username_cannot_climb_out_of_the_profile_path():
    shown, probed = _request_url('{urlMain}/users/{username}', '..')
    assert shown == probed == 'https://example.test/users/%2E%2E'


def test_probe_url_encodes_the_same_way():
    shown, probed = _request_url(
        '{urlMain}/{username}', 'a/b', urlProbe='https://example.test/api/{username}'
    )
    assert shown == 'https://example.test/a%2Fb'
    assert probed == 'https://example.test/api/a%2Fb'


def test_web_form_decodes_pasted_percent_encoded_username():
    from werkzeug.datastructures import MultiDict
    from maigret.web.app import parse_usernames

    form = MultiDict({'usernames': '%D0%90%D0%BB%D0%B5%D0%BA alice, 100%'})
    assert parse_usernames(form) == ['Алек', 'alice', '100%']
