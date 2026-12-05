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
        ("tube/lily89", "tube/lily89"),   # XShaker: a path inside the name is intended
        ("../torvalds", "%2E%2E/torvalds"),
        ("a/../b", "a/%2E%2E/b"),
        ("a/./b", "a/%2E/b"),
        ("a/.b", "a/.b"),
        ("..a", "..a"),
        ("...", "%2E%2E%2E"),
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


def test_path_username_is_kept_but_cannot_climb():
    shown, probed = _request_url('{urlMain}/{username}.html', 'tube/lily89')
    assert shown == probed == 'https://example.test/tube/lily89.html'
    shown, probed = _request_url('{urlMain}/users/{username}', '../admin')
    assert shown == probed == 'https://example.test/users/%2E%2E/admin'


def test_dot_segment_username_cannot_climb_out_of_the_profile_path():
    shown, probed = _request_url('{urlMain}/users/{username}', '..')
    assert shown == probed == 'https://example.test/users/%2E%2E'


def test_probe_url_encodes_the_same_way():
    shown, probed = _request_url(
        '{urlMain}/{username}', '../b', urlProbe='https://example.test/api/{username}'
    )
    assert shown == 'https://example.test/%2E%2E/b'
    assert probed == 'https://example.test/api/%2E%2E/b'


def test_web_form_decodes_pasted_percent_encoded_username():
    from werkzeug.datastructures import MultiDict
    from maigret.web.app import parse_usernames

    form = MultiDict({'usernames': '%D0%90%D0%BB%D0%B5%D0%BA alice, 100%'})
    assert parse_usernames(form) == ['Алек', 'alice', '100%']


def test_cli_decodes_percent_encoded_names_from_args_and_input_file(tmp_path, monkeypatch):
    """The command line and --input-file agree, and --ignore-ids matches either spelling."""
    import asyncio
    import maigret.maigret as m
    from maigret.maigret import main

    seen = []

    async def fake_search(*args, **kwargs):
        seen.append(kwargs['username'])
        return {}

    monkeypatch.setattr(m, 'maigret', fake_search)
    names = tmp_path / 'names.txt'
    names.write_text('%D0%91%D0%BE%D1%80%D0%B8%D1%81\nplain\n', encoding='utf-8')
    monkeypatch.setattr(
        'sys.argv',
        ['maigret', '%D0%90%D0%BB%D0%B5%D0%BA', '--input-file', str(names),
         '--ignore-ids', 'plain', '--no-progressbar', '--no-recursion', '--no-extracting',
         '--db', 'tests/db.json', '--top-sites', '1', '--no-autoupdate'],
    )
    try:
        asyncio.run(main())
    except SystemExit:
        pass
    assert 'Алек' in seen and 'Борис' in seen
    assert 'plain' not in seen
