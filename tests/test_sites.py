"""Maigret Database test functions"""

import json
import logging
import re
import time

from typing import Any, Dict

import pytest

from maigret.sites import MaigretDatabase, MaigretEngine, MaigretSite

EXAMPLE_DB: Dict[str, Any] = {
    'engines': {
        "XenForo": {
            "presenseStrs": ["XenForo"],
            "site": {
                "absenceStrs": [
                    "The specified member cannot be found. Please enter a member's entire name.",
                ],
                "checkType": "message",
                "errors": {"You must be logged-in to do that.": "Login required"},
                "url": "{urlMain}{urlSubpath}/members/?username={username}",
            },
        },
    },
    'sites': {
        "Amperka": {
            "engine": "XenForo",
            "rank": 121613,
            "tags": ["ru"],
            "urlMain": "http://forum.amperka.ru",
            "usernameClaimed": "adam",
            "usernameUnclaimed": "noonewouldeverusethis7",
        },
    },
}


def test_load_empty_db_from_str():
    db = MaigretDatabase()
    db.load_from_str('{"engines": {}, "sites": {}}')

    assert db.sites == []
    assert db.engines == []


def test_load_valid_db():
    db = MaigretDatabase()
    db.load_from_json(EXAMPLE_DB)

    assert len(db.sites) == 1
    assert len(db.engines) == 1

    assert db.sites[0].name == 'Amperka'
    assert db.engines[0].name == 'XenForo'


def test_site_json_dump():
    db = MaigretDatabase()
    db.load_from_json(EXAMPLE_DB)

    init_keys = EXAMPLE_DB['sites']['Amperka'].keys()
    # contains engine data
    obj_keys = db.sites[0].json.keys()

    assert set(init_keys).issubset(set(obj_keys))


def test_site_correct_initialization():
    db = MaigretDatabase()
    db.load_from_json(EXAMPLE_DB)

    xenforo = db.engines[0]
    assert xenforo.name == 'XenForo'
    assert xenforo.site['checkType'] == 'message'

    amperka = db.sites[0]
    assert amperka.name == 'Amperka'
    assert amperka.check_type == 'message'


def test_site_stats_are_instance_local():
    first = MaigretSite('First', {})
    second = MaigretSite('Second', {})

    first.stats['presense_flag'] = 'profile marker'

    assert first.stats is not second.stats
    assert 'presense_flag' not in second.stats


def test_site_default_check_type_and_engine_precedence():
    site = MaigretSite('DefaultCheck', {'urlMain': 'https://example.com'})

    assert site.check_type == 'status_code'

    explicit_site = MaigretSite(
        'ExplicitCheck',
        {'urlMain': 'https://example.com', 'checkType': 'message'},
    )

    assert explicit_site.check_type == 'message'

    engine = MaigretEngine(
        'ExampleEngine',
        {'site': {'checkType': 'message'}},
    )
    site.update_from_engine(engine)

    assert site.check_type == 'message'


def test_engine_entry_saved_without_its_engine_gets_no_check_type(tmp_path):
    """Saving a site before update_from_engine must not invent a checkType.

    The constructor default used to be written out as an entry-level
    "status_code" on top of the engine's "message", and 318 forum and wiki
    entries reached data.json that way, many of them reporting every username
    as found.
    """
    db = MaigretDatabase()
    db.load_from_json({'engines': EXAMPLE_DB['engines'], 'sites': {}})
    db.update_site(MaigretSite('Amperka', dict(EXAMPLE_DB['sites']['Amperka'])))
    db.save_to_file(str(tmp_path / 'data.json'))

    saved = json.loads((tmp_path / 'data.json').read_text())['sites']['Amperka']
    assert 'checkType' not in saved

    reloaded = MaigretDatabase().load_from_path(str(tmp_path / 'data.json'))
    assert reloaded.sites[0].check_type == 'message'


def test_site_strip_engine_data():
    db = MaigretDatabase()
    db.load_from_json(EXAMPLE_DB)

    amperka = db.sites[0]
    amperka_stripped = amperka.strip_engine_data()

    assert amperka_stripped.json == EXAMPLE_DB['sites']['Amperka']


def test_saving_database_preserves_site_url_detector(tmp_path):
    db = MaigretDatabase()
    db.load_from_json(EXAMPLE_DB)
    amperka = db.sites[0]

    db.save_to_file(str(tmp_path / 'data.json'))

    assert (
        amperka.detect_username('http://forum.amperka.ru/members/?username=test')
        == 'test'
    )


def test_site_strip_engine_data_with_site_prior_updates():
    db = MaigretDatabase()
    UPDATED_EXAMPLE_DB = dict(EXAMPLE_DB)
    UPDATED_EXAMPLE_DB['sites']['Amperka']['absenceStrs'] = ["test"]
    db.load_from_json(UPDATED_EXAMPLE_DB)

    amperka = db.sites[0]
    amperka_stripped = amperka.strip_engine_data()

    assert amperka_stripped.json == UPDATED_EXAMPLE_DB['sites']['Amperka']


def test_saving_site_error():
    db = MaigretDatabase()

    DB = dict(EXAMPLE_DB)
    DB['sites']['Amperka']['errors'] = {'error1': 'text1'}

    db.load_from_json(DB)

    amperka = db.sites[0]
    assert len(amperka.errors) == 2
    assert len(amperka.errors_dict) == 2

    assert amperka.strip_engine_data().errors == {'error1': 'text1'}
    assert amperka.strip_engine_data().json['errors'] == {'error1': 'text1'}


def test_site_scalar_field_wins_over_engine(caplog):
    """An engine is a template; a value the entry states itself is an exception.

    Before this, the engine overwrote the site's scalar fields, so a
    hand-written `urlProbe` was ignored at runtime - and then removed from
    data.json by strip_engine_data on the next save, without a warning.
    """
    site = MaigretSite(
        'Example',
        {
            'urlMain': 'https://example.com',
            'urlProbe': 'https://example.com/site-specific?u={username}',
        },
    )
    engine = MaigretEngine(
        'ExampleEngine',
        {
            'site': {
                'url': '{urlMain}/u/{username}',
                'urlProbe': '{urlMain}/engine-default?u={username}',
                'checkType': 'message',
            },
        },
    )

    with caplog.at_level(logging.WARNING):
        site.update_from_engine(engine)

    assert site.url_probe == 'https://example.com/site-specific?u={username}'
    # fields the site said nothing about still come from the engine
    assert site.url == '{urlMain}/u/{username}'
    assert site.check_type == 'message'
    assert any('overrides engine' in r.getMessage() for r in caplog.records)


def test_strip_engine_data_keeps_site_override():
    """The override has to survive a save, or it disappears from the database."""
    site = MaigretSite(
        'Example',
        {
            'urlMain': 'https://example.com',
            'urlProbe': 'https://example.com/site-specific?u={username}',
        },
    )
    engine = MaigretEngine(
        'ExampleEngine',
        {
            'site': {
                'url': '{urlMain}/u/{username}',
                'urlProbe': '{urlMain}/engine-default?u={username}',
                'checkType': 'message',
            },
        },
    )
    site.update_from_engine(engine)

    stripped = site.strip_engine_data()

    assert stripped.json['urlProbe'] == 'https://example.com/site-specific?u={username}'
    # what did come from the engine is still stripped
    assert 'url' not in stripped.json
    assert 'checkType' not in stripped.json


def test_constructor_defaults_do_not_count_as_site_overrides(caplog):
    """Only what the entry stated counts - not what __init__ filled in.

    `alexa_rank` is set to sys.maxsize for every entry that does not carry one,
    so keying the rule off the instance dict made seventeen op.gg sites keep
    that placeholder instead of the rank their engine supplies.
    """
    site = MaigretSite('Example', {'urlMain': 'https://example.com'})
    engine = MaigretEngine(
        'ExampleEngine',
        {'site': {'url': '{urlMain}/u/{username}', 'alexaRank': 331}},
    )

    with caplog.at_level(logging.WARNING):
        site.update_from_engine(engine)

    assert site.alexa_rank == 331
    assert not [r for r in caplog.records if 'overrides engine' in r.getMessage()]


def test_update_from_engine_warns_on_conflicting_dict_entries(caplog):
    site = MaigretSite(
        'Example',
        {
            'urlMain': 'https://example.com',
            'url': 'https://example.com/{username}',
            'errors': {
                'Shared marker': 'site value',
                'Same marker': 'same value',
            },
        },
    )
    engine = MaigretEngine(
        'ExampleEngine',
        {
            'site': {
                'errors': {
                    'Shared marker': 'engine value',
                    'Same marker': 'same value',
                    'Engine marker': 'engine-only value',
                },
            },
        },
    )

    with caplog.at_level(logging.WARNING):
        site.update_from_engine(engine)

    assert site.errors == {
        'Shared marker': 'engine value',
        'Same marker': 'same value',
        'Engine marker': 'engine-only value',
    }
    assert 'Example' in caplog.text
    assert 'errors' in caplog.text
    assert 'Shared marker' in caplog.text
    assert 'Same marker' not in caplog.text


def test_site_url_detector():
    db = MaigretDatabase()
    db.load_from_json(EXAMPLE_DB)

    assert (
        db.sites[0].url_regexp.pattern
        == r'^https?://(www\.|m\.)?forum\.amperka\.ru/members/\?username=(?P<_maigret_username>.+?)/?(?:[?#].*)?$'
    )
    assert (
        db.sites[0].detect_username('http://forum.amperka.ru/members/?username=test')
        == 'test'
    )


def test_extract_id_from_url_skips_none_groups():
    site = MaigretSite(
        "Example",
        {
            "urlMain": "https://example.com",
            "url": "https://example.com/{username}",
        },
    )
    site.url_regexp = re.compile(r"^https://example\.com/([^/?#]+)(?:/(.*))?$")

    assert site.extract_id_from_url("https://example.com/username") == (
        "username",
        "username",
    )


def test_extract_id_from_url_handles_literal_dollar_prefix():
    site = MaigretSite(
        "Cash App",
        {
            "urlMain": "https://cash.app",
            "url": "https://cash.app/${username}",
        },
    )

    assert site.extract_id_from_url("https://cash.app/$alice") == (
        "alice",
        "username",
    )


def test_ranked_sites_dict():
    db = MaigretDatabase()
    db.update_site(MaigretSite('3', {'alexaRank': 1000, 'engine': 'ucoz'}))
    db.update_site(MaigretSite('1', {'alexaRank': 2, 'tags': ['forum']}))
    db.update_site(MaigretSite('2', {'alexaRank': 10, 'tags': ['ru', 'forum']}))

    # sorting
    assert list(db.ranked_sites_dict().keys()) == ['1', '2', '3']
    assert list(db.ranked_sites_dict(top=2).keys()) == ['1', '2']
    assert list(db.ranked_sites_dict(reverse=True, top=2).keys()) == ['3', '2']

    # filtering by tags
    assert list(db.ranked_sites_dict(tags=['ru'], top=2).keys()) == ['2']
    assert list(db.ranked_sites_dict(tags=['forum']).keys()) == ['1', '2']

    # filtering by engine
    assert list(db.ranked_sites_dict(tags=['ucoz']).keys()) == ['3']

    # disjunction
    assert list(db.ranked_sites_dict(names=['2'], tags=['forum']).keys()) == ['2']
    assert list(db.ranked_sites_dict(names=['2'], tags=['ucoz']).keys()) == []
    assert list(db.ranked_sites_dict(names=['4'], tags=['ru']).keys()) == []

    # reverse
    assert list(db.ranked_sites_dict(reverse=True).keys()) == ['3', '2', '1']


def test_ranked_sites_dict_names():
    db = MaigretDatabase()
    db.update_site(MaigretSite('3', {'alexaRank': 30}))
    db.update_site(MaigretSite('1', {'alexaRank': 2}))
    db.update_site(MaigretSite('2', {'alexaRank': 10}))

    # filtering by names
    assert list(db.ranked_sites_dict(names=['1', '2']).keys()) == ['1', '2']
    assert list(db.ranked_sites_dict(names=['2', '3']).keys()) == ['2', '3']


def test_ranked_sites_dict_disabled():
    db = MaigretDatabase()
    db.update_site(MaigretSite('1', {'disabled': True}))
    db.update_site(MaigretSite('2', {}))

    assert len(db.ranked_sites_dict()) == 2
    assert len(db.ranked_sites_dict(disabled=False)) == 1


def test_ranked_sites_dict_id_type():
    db = MaigretDatabase()
    db.update_site(MaigretSite('1', {}))
    db.update_site(MaigretSite('2', {'type': 'username'}))
    db.update_site(MaigretSite('3', {'type': 'gaia_id'}))

    assert len(db.ranked_sites_dict()) == 2
    assert len(db.ranked_sites_dict(id_type='username')) == 2
    assert len(db.ranked_sites_dict(id_type='gaia_id')) == 1


def test_ranked_sites_dict_excluded_tags():
    db = MaigretDatabase()
    db.update_site(MaigretSite('3', {'alexaRank': 1000, 'engine': 'ucoz'}))
    db.update_site(MaigretSite('1', {'alexaRank': 2, 'tags': ['forum']}))
    db.update_site(MaigretSite('2', {'alexaRank': 10, 'tags': ['ru', 'forum']}))

    # excluding by tag
    assert list(db.ranked_sites_dict(excluded_tags=['ru']).keys()) == ['1', '3']
    assert list(db.ranked_sites_dict(excluded_tags=['forum']).keys()) == ['3']

    # excluding by engine
    assert list(db.ranked_sites_dict(excluded_tags=['ucoz']).keys()) == ['1', '2']

    # combining include and exclude tags
    assert list(db.ranked_sites_dict(tags=['forum'], excluded_tags=['ru']).keys()) == [
        '1'
    ]

    # excluding non-existent tag has no effect
    assert list(db.ranked_sites_dict(excluded_tags=['nonexistent']).keys()) == [
        '1',
        '2',
        '3',
    ]

    # exclude all
    assert list(db.ranked_sites_dict(excluded_tags=['forum', 'ucoz']).keys()) == []


def test_ranked_sites_dict_tag_filter_is_case_insensitive():
    # The include (whitelist) tag filter must be case-insensitive, like the
    # exclude (blacklist) filter and every sibling lambda (name/source/engine),
    # all of which lowercase the site-side value. A site tagged 'US' must be
    # found by tags=['us'] just as it is excluded by excluded_tags=['us'].
    db = MaigretDatabase()
    db.update_site(MaigretSite('1', {'alexaRank': 2, 'tags': ['US']}))

    assert list(db.ranked_sites_dict(tags=['us']).keys()) == ['1']
    # the blacklist already treats the same tag case-insensitively
    assert list(db.ranked_sites_dict(excluded_tags=['us']).keys()) == []


def test_ranked_sites_dict_excluded_tags_with_top():
    """Excluded tags should also prevent mirrors from being included."""
    db = MaigretDatabase()
    db.update_site(
        MaigretSite('Parent', {'alexaRank': 1, 'tags': ['forum'], 'type': 'username'})
    )
    db.update_site(
        MaigretSite(
            'Mirror',
            {
                'alexaRank': 999999,
                'source': 'Parent',
                'tags': ['forum'],
                'type': 'username',
            },
        )
    )
    db.update_site(
        MaigretSite('Other', {'alexaRank': 2, 'tags': ['coding'], 'type': 'username'})
    )

    # Without exclusion, mirror should be included
    result = db.ranked_sites_dict(top=1, id_type='username')
    assert 'Parent' in result
    assert 'Mirror' in result

    # With exclusion of 'forum', both Parent and Mirror should be excluded
    result = db.ranked_sites_dict(top=2, excluded_tags=['forum'], id_type='username')
    assert 'Parent' not in result
    assert 'Mirror' not in result
    assert 'Other' in result


def test_ranked_sites_dict_mirrors_disabled_parent():
    """Mirror is included when parent ranks in top N but parent is disabled."""
    db = MaigretDatabase()
    db.update_site(
        MaigretSite(
            'ParentPlatform',
            {'alexaRank': 5, 'disabled': True, 'type': 'username'},
        )
    )
    db.update_site(
        MaigretSite(
            'OtherSite',
            {'alexaRank': 100, 'type': 'username'},
        )
    )
    db.update_site(
        MaigretSite(
            'MirrorSite',
            {
                'alexaRank': 99999999,
                'source': 'ParentPlatform',
                'type': 'username',
            },
        )
    )

    result = db.ranked_sites_dict(top=1, disabled=False, id_type='username')
    assert list(result.keys()) == ['OtherSite', 'MirrorSite']


def test_ranked_sites_dict_mirrors_no_extra_without_parent_in_top():
    db = MaigretDatabase()
    db.update_site(MaigretSite('A', {'alexaRank': 1, 'type': 'username'}))
    db.update_site(
        MaigretSite(
            'B',
            {'alexaRank': 2, 'source': 'NotInDb', 'type': 'username'},
        )
    )

    assert list(db.ranked_sites_dict(top=1, id_type='username').keys()) == ['A']


def test_get_url_template():
    site = MaigretSite(
        "test",
        {
            "urlMain": "https://ya.ru/",
            "url": "{urlMain}{urlSubpath}/members/?username={username}",
        },
    )
    assert (
        site.get_url_template()
        == "{urlMain}{urlSubpath}/members/?username={username} (no engine)"
    )

    site = MaigretSite(
        "test",
        {
            "urlMain": "https://ya.ru/",
            "url": "https://{username}.ya.ru",
        },
    )
    assert site.get_url_template() == "SUBDOMAIN"


def test_update_site_replaces_existing_entry():
    """update_site() must replace the list element, not just rebind a loop variable."""
    db = MaigretDatabase()
    db.update_site(
        MaigretSite('Example', {'urlMain': 'https://example.com', 'disabled': False})
    )

    updated = MaigretSite(
        'Example', {'urlMain': 'https://example.com', 'disabled': True}
    )
    db.update_site(updated)

    # The database must contain exactly one entry and it must be the updated one
    assert len(db.sites) == 1
    assert db.sites_dict['Example'].disabled is True


def test_update_site_appends_when_name_not_found():
    """update_site() must append when no site with that name exists."""
    db = MaigretDatabase()
    db.update_site(MaigretSite('Alpha', {'urlMain': 'https://alpha.com'}))
    db.update_site(MaigretSite('Beta', {'urlMain': 'https://beta.com'}))

    assert len(db.sites) == 2
    assert 'Alpha' in db.sites_dict
    assert 'Beta' in db.sites_dict


def test_has_site_url_or_name(default_db):
    # by the same url or partial match
    assert default_db.has_site("https://aback.com.ua/user/") == True
    assert default_db.has_site("https://aback.com.ua") == True

    # acceptable partial match
    assert default_db.has_site("https://aback.com.ua/use") == True
    assert default_db.has_site("https://aback.com") == True

    # by name
    assert default_db.has_site("Aback") == True

    # false
    assert default_db.has_site("https://aeifgoai3h4g8a3u4g5") == False
    assert default_db.has_site("aeifgoai3h4g8a3u4g5") == False


def test_mirrors_is_a_declared_field():
    """`mirrors` is read at runtime in checking.py, so the class must declare it.

    Undeclared fields are reported as unreadable by get_db_stats, and the retry
    path used to gate on hasattr, which is true for any site once declared.
    """
    plain = MaigretSite("plain", {"urlMain": "https://example.com"})
    mirrored = MaigretSite(
        "mirrored", {"urlMain": "https://example.com", "mirrors": ["https://mirror.example.com"]}
    )

    assert plain.mirrors == []
    assert plain.unknown_fields == []
    assert mirrored.mirrors == ["https://mirror.example.com"]
    assert mirrored.unknown_fields == []


class _FakeResponse:
    status_code = 200

    def json(self):
        return EXAMPLE_DB


def _capture_requests_get(monkeypatch):
    import requests

    calls = []

    def fake_get(**kwargs):
        calls.append(kwargs)
        return _FakeResponse()

    monkeypatch.setattr(requests, "get", fake_get)
    return calls


def test_load_from_http_without_proxy_leaves_environment_in_charge(monkeypatch):
    calls = _capture_requests_get(monkeypatch)

    db = MaigretDatabase().load_from_path("https://example.com/data.json")

    assert len(db.sites) == len(EXAMPLE_DB["sites"])
    assert calls[0]["proxies"] is None
    assert calls[0]["timeout"] == 60


def test_load_from_http_routes_through_http_proxy(monkeypatch):
    calls = _capture_requests_get(monkeypatch)

    MaigretDatabase().load_from_path(
        "https://example.com/data.json", proxy="http://127.0.0.1:8080"
    )

    assert calls[0]["proxies"] == {
        "http": "http://127.0.0.1:8080",
        "https": "http://127.0.0.1:8080",
    }


def test_load_from_http_resolves_dns_through_socks5_proxy(monkeypatch):
    calls = _capture_requests_get(monkeypatch)

    MaigretDatabase().load_from_path(
        "https://example.com/data.json", proxy="socks5://127.0.0.1:9050"
    )

    assert calls[0]["proxies"] == {
        "http": "socks5h://127.0.0.1:9050",
        "https": "socks5h://127.0.0.1:9050",
    }


def test_load_from_http_keeps_socks5h_proxy(monkeypatch):
    calls = _capture_requests_get(monkeypatch)

    MaigretDatabase().load_from_path(
        "https://example.com/data.json", proxy="socks5h://user:pw@127.0.0.1:9050"
    )

    assert calls[0]["proxies"]["https"] == "socks5h://user:pw@127.0.0.1:9050"


def test_load_from_file_ignores_proxy(tmp_path, monkeypatch):
    calls = _capture_requests_get(monkeypatch)
    db_file = tmp_path / "data.json"
    db_file.write_text(json.dumps(EXAMPLE_DB), encoding="utf-8")

    db = MaigretDatabase().load_from_path(str(db_file), proxy="socks5://127.0.0.1:9050")

    assert len(db.sites) == len(EXAMPLE_DB["sites"])
    assert calls == []


@pytest.mark.parametrize(
    "template, profile, expected",
    [
        (
            "https://example.com/index.php?c[users]={username}&o=relevance",
            "https://example.com/index.php?c[users]=alice&o=relevance",
            "alice",
        ),
        (
            "https://example.com/members/{username}/(profile)",
            "https://example.com/members/alice/(profile)",
            "alice",
        ),
        (
            "https://example.com/u+/{username}",
            "https://example.com/u+/alice",
            "alice",
        ),
        (
            "https://example.com/archive/*/{username}*",
            "https://example.com/archive/*/alice*",
            "alice",
        ),
        (
            "https://example.com/u+/{username}",
            "https://example.com/uu/alice",
            None,
        ),
    ],
)
def test_profile_url_treats_static_regex_symbols_as_literals(
    template, profile, expected
):
    site = MaigretSite("Example", {"urlMain": "https://example.com", "url": template})

    assert site.detect_username(profile) == expected
    assert site.extract_id_from_url(profile) == (
        (expected, "username") if expected is not None else None
    )


def test_profile_url_preserves_username_regex():
    site = MaigretSite(
        "Example",
        {
            "urlMain": "https://example.com",
            "url": "https://example.com/u+/{username}",
            "regexCheck": "^[a-z][a-z0-9_]+$",
        },
    )

    assert site.detect_username("https://example.com/u+/alice_1") == "alice_1"
    assert site.detect_username("https://example.com/u+/123") is None


@pytest.mark.parametrize(
    "regex, username",
    [
        (r"^([a-zA-Z0-9_]){1,15}$", "blue"),
        (r"^[a-zA-Z0-9]+(-[a-zA-Z0-9]+)*$", "alice-bob"),
        (r"^[a-zA-Z0-9]+(-[a-zA-Z0-9]+)*$", "alice"),
    ],
)
def test_profile_url_extracts_full_username_with_capturing_groups(regex, username):
    site = MaigretSite(
        "Example",
        {
            "url": "https://example.com/users/{username}",
            "regexCheck": regex,
        },
    )
    url = f"https://www.example.com/users/{username}"

    assert site.detect_username(url) == username
    assert site.extract_id_from_url(url) == (username, "username")
    assert MaigretDatabase().update_site(site).extract_ids_from_url(url) == {
        username: "username"
    }


@pytest.mark.parametrize(
    "url, username",
    [
        ("https://flipboard.com/@blue", "blue"),
        ("https://www.house-mixes.com/profile/alice-bob", "alice-bob"),
    ],
)
def test_extract_full_username_using_database_patterns(default_db, url, username):
    assert default_db.extract_ids_from_url(url) == {username: "username"}


def test_get_db_stats_handles_empty_database():
    """`maigret --stats` must not crash on an empty site database."""
    db = MaigretDatabase()
    db.load_from_str('{"engines": {}, "sites": {}}')

    plain = db.get_db_stats()
    assert '0/0 = 0.0%' in plain

    markdown = db.get_db_stats(is_markdown=True)
    assert '0/0 = 0.0%' in markdown


def test_get_db_stats_handles_all_sites_disabled():
    """`maigret --stats` must not crash when no site is enabled."""
    db = MaigretDatabase()
    db.load_from_str(
        '{"engines": {}, "sites": {'
        '"Example": {'
        '"urlMain": "https://example.com",'
        '"url": "https://example.com/{username}",'
        '"disabled": true'
        '}}}'
    )

    stats = db.get_db_stats()
    assert '0/1 = 0.0%' in stats


def test_get_db_stats_reports_enabled_share():
    """Percentages are computed against enabled and total site counts."""
    db = MaigretDatabase()
    db.load_from_str(
        '{"engines": {}, "sites": {'
        '"Enabled": {'
        '"urlMain": "https://enabled.example.com",'
        '"url": "https://enabled.example.com/{username}"'
        '},'
        '"Disabled": {'
        '"urlMain": "https://disabled.example.com",'
        '"url": "https://disabled.example.com/{username}",'
        '"disabled": true'
        '}}}'
    )

    stats = db.get_db_stats()
    assert '1/2 = 50.0%' in stats


@pytest.mark.parametrize(
    "regex_check, profile",
    [
        (r"^[^\.]+$", "https://example.com/alice?ref=share"),
        (r"^[^\.]+$", "https://example.com/alice#posts"),
        (r"^[^\.]+$", "https://example.com/alice/?ref=share"),
        (r"^\S+$", "https://example.com/alice?ref=share#posts"),
    ],
)
def test_detect_username_ignores_query_and_fragment_with_permissive_regex(
    regex_check, profile
):
    site = MaigretSite(
        "Example",
        {
            "urlMain": "https://example.com",
            "url": "https://example.com/{username}",
            "regexCheck": regex_check,
        },
    )

    assert site.detect_username(profile) == "alice"


def test_detect_username_keeps_query_when_the_template_uses_it():
    site = MaigretSite(
        "Example",
        {
            "urlMain": "https://example.com",
            "url": "https://example.com/profile.php?u={username}",
            "regexCheck": r"^[^\.]+$",
        },
    )

    assert site.detect_username("https://example.com/profile.php?u=alice") == "alice"


def test_site_does_not_equal_empty_or_blank_string():
    site = MaigretSite('Alpha', {'url': 'https://alpha.example/{username}', 'urlMain': 'https://alpha.example'})

    assert not (site == '')
    assert not (site == '   ')


def test_database_does_not_contain_empty_string():
    db = MaigretDatabase()
    db.update_site(MaigretSite('Alpha', {'url': 'https://alpha.example/{username}', 'urlMain': 'https://alpha.example'}))

    assert '' not in db
    assert 'alpha' in db
    assert ' alpha.example ' in db


def _filter_db():
    db = MaigretDatabase()
    db.update_site(MaigretSite('Alpha', {'url': 'https://alpha.example/{username}', 'urlMain': 'https://alpha.example', 'tags': ['photo']}))
    db.update_site(MaigretSite('Beta', {'url': 'https://beta.example/{username}', 'urlMain': 'https://beta.example', 'tags': ['music']}))
    return db


def test_ranked_sites_names_ignore_surrounding_spaces():
    assert list(_filter_db().ranked_sites_dict(names=[' alpha '])) == ['Alpha']


def test_ranked_sites_tags_ignore_surrounding_spaces():
    assert list(_filter_db().ranked_sites_dict(tags=[' Music'])) == ['Beta']


def test_ranked_sites_excluded_tags_ignore_surrounding_spaces():
    assert list(_filter_db().ranked_sites_dict(excluded_tags=[' photo '])) == ['Beta']


def test_site_false_override_round_trips_against_true_engine(tmp_path):
    """Explicit false overriding a true engine default must survive save/reload."""
    raw_db = {
        'engines': {
            'ExampleEngine': {
                'site': {
                    'url': '{urlMain}/{username}',
                    'checkType': 'status_code',
                    'ignore403': True,
                }
            }
        },
        'sites': {
            'Example': {
                'engine': 'ExampleEngine',
                'urlMain': 'https://example.com',
                'ignore403': False,
            }
        },
    }
    db = MaigretDatabase().load_from_json(raw_db)
    site = db.sites_dict['Example']
    assert site.ignore403 is False
    assert site.strip_engine_data().json['ignore403'] is False

    out_path = tmp_path / 'data.json'
    db.save_to_file(str(out_path))
    saved_site = json.loads(out_path.read_text(encoding='utf-8'))['sites']['Example']
    assert saved_site['ignore403'] is False

    reloaded = MaigretDatabase().load_from_path(str(out_path))
    assert reloaded.sites_dict['Example'].ignore403 is False


def test_site_redundant_false_is_omitted():
    """Redundant false values matching class or engine defaults are not written."""
    standalone = MaigretSite(
        'Standalone',
        {'urlMain': 'https://example.com', 'disabled': False, 'ignore403': False},
    )
    assert 'disabled' not in standalone.json
    assert 'ignore403' not in standalone.json

    raw_db = {
        'engines': {
            'ExampleEngine': {
                'site': {
                    'url': '{urlMain}/{username}',
                    'ignore403': False,
                }
            }
        },
        'sites': {
            'Example': {
                'engine': 'ExampleEngine',
                'urlMain': 'https://example.com',
                'ignore403': False,
            }
        },
    }
    db = MaigretDatabase().load_from_json(raw_db)
    assert 'ignore403' not in db.sites_dict['Example'].strip_engine_data().json


def test_site_zero_and_non_default_values_are_preserved(tmp_path):
    """Numeric 0 / 0.0 and empty-filter boundaries behave distinctly from False."""
    db = MaigretDatabase().load_from_json(
        {
            'engines': {},
            'sites': {
                'Example': {
                    'urlMain': 'https://example.com',
                    'rank': 0,
                    'weight': 0.0,
                    'usernameClaimed': 'username',
                    'headers': {},
                    'tags': [],
                    'urlProbe': None,
                    'urlSubpath': '',
                }
            },
        }
    )
    dumped = db.sites_dict['Example'].json
    assert dumped['rank'] == 0
    assert type(dumped['rank']) is int
    assert dumped['weight'] == 0.0
    assert dumped['usernameClaimed'] == 'username'
    assert 'headers' not in dumped
    assert 'tags' not in dumped
    assert 'urlProbe' not in dumped
    assert 'urlSubpath' not in dumped
    assert 'type' not in dumped

    out_path = tmp_path / 'data.json'
    db.save_to_file(str(out_path))
    reloaded = MaigretDatabase().load_from_path(str(out_path))
    assert reloaded.sites_dict['Example'].__dict__['rank'] == 0
    assert reloaded.sites_dict['Example'].__dict__['weight'] == 0.0


def test_save_to_file_keeps_the_old_file_when_the_write_fails(tmp_path, monkeypatch):
    target = tmp_path / "data.json"
    target.write_text("old contents")
    db = MaigretDatabase().load_from_str('{"sites": {}, "engines": {}, "tags": []}')

    real_open = open

    def failing_open(name, mode="r", *args, **kwargs):
        f = real_open(name, mode, *args, **kwargs)
        if "w" in mode:
            def boom(_):
                raise OSError("disk full")
            f.write = boom
        return f

    monkeypatch.setattr("builtins.open", failing_open)
    with pytest.raises(OSError):
        db.save_to_file(str(target))
    monkeypatch.undo()

    assert target.read_text() == "old contents"
    assert [p.name for p in tmp_path.iterdir()] == ["data.json"]


def test_extract_id_from_url_decodes_percent_encoded_username():
    """A profile link found on a page carries a non-ASCII name percent-encoded.
    Searched as is, it would be encoded a second time ("%25D0...", #459)."""
    site = MaigretSite(
        "Example",
        {
            "urlMain": "https://example.com",
            "url": "https://example.com/users/{username}",
        },
    )
    url = "https://example.com/users/%D0%90%D0%BB%D0%B5%D0%BA%D1%81/"

    assert site.extract_id_from_url(url) == ("Алекс", "username")
    assert MaigretDatabase().update_site(site).extract_ids_from_url(url) == {
        "Алекс": "username"
    }


def test_extract_id_from_url_keeps_percent_encoded_slash():
    """quote_username() leaves "/" as is, so "a/b" would be requested as another path."""
    site = MaigretSite(
        "Example",
        {
            "urlMain": "https://example.com",
            "url": "https://example.com/users/{username}",
        },
    )
    assert site.extract_id_from_url("https://example.com/users/a%2Fb") == (
        "a%2Fb",
        "username",
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/alice/my-track",
        "https://example.com/alice/my-track/",
        "https://example.com/alice/sets/album?si=1",
    ],
)
def test_extract_id_from_url_skips_links_below_a_profile(url):
    """A link to a post or a track is not a profile, "alice/my-track" is not a name."""
    site = MaigretSite(
        "Example",
        {
            "urlMain": "https://example.com",
            "url": "https://example.com/{username}",
            "usernameClaimed": "blue",
        },
    )

    assert site.extract_id_from_url(url) is None
    assert MaigretDatabase().update_site(site).extract_ids_from_url(url) == {}
    assert site.extract_id_from_url("https://example.com/alice/") == (
        "alice",
        "username",
    )


@pytest.mark.parametrize(
    "template, claimed, url, username",
    [
        # the site has accounts with a "/" in the name
        (
            "https://example.com/{username}.html",
            "tube/lily89",
            "https://example.com/tube/alice.html",
            "tube/alice",
        ),
        # "/" is not a path separator in a query string
        (
            "https://example.com/search.php?author={username}",
            "blue",
            "https://example.com/search.php?author=alice/bob",
            "alice/bob",
        ),
    ],
)
def test_extract_id_from_url_keeps_slash_that_is_part_of_a_name(
    template, claimed, url, username
):
    site = MaigretSite(
        "Example",
        {
            "urlMain": "https://example.com",
            "url": template,
            "usernameClaimed": claimed,
        },
    )

    assert site.extract_id_from_url(url) == (username, "username")


def test_extract_id_from_url_keeps_percent_escapes_of_other_id_types():
    id_site = MaigretSite(
        "Example ID",
        {
            "urlMain": "https://example.com",
            "url": "https://example.com/id/{username}",
            "type": "vk_id",
        },
    )
    assert id_site.extract_id_from_url("https://example.com/id/%41%42") == (
        "%41%42",
        "vk_id",
    )


@pytest.mark.parametrize(
    "regex_check, name",
    [
        (r"\w+_\w+", "_a" * 200),
        (r"\w+_\w+", "a" * 80000),
        (r"\w{4,32}", "a" * 3000),
        (r"[A-Za-z0-9][A-Za-z0-9_-]{0,24}", "a" * 3000),
        (r"[a-z0-9]{4,16}", "a" * 3000),
    ],
)
def test_detect_username_in_a_long_link(regex_check, name):
    site = MaigretSite(
        "Example",
        {
            "urlMain": "https://example.com",
            "url": "https://example.com/{username}",
            "regexCheck": regex_check,
        },
    )

    started = time.perf_counter()
    assert site.detect_username(f"https://example.com/{name}!/posts") is None
    assert time.perf_counter() - started < 1


def test_ranked_sites_dict_disabled_tag_selects_disabled_sites():
    db = MaigretDatabase()
    db.update_site(MaigretSite('On', {'urlMain': 'https://on.example'}))
    db.update_site(MaigretSite('Off', {'urlMain': 'https://off.example', 'disabled': True}))

    assert list(db.ranked_sites_dict(tags=['disabled'])) == ['Off']
    assert list(db.ranked_sites_dict(tags=['Disabled'])) == ['Off']


def test_ranked_sites_dict_disabled_tag_combined_with_another():
    db = MaigretDatabase()
    for name, tags, disabled in [
        ('UsOn', ['us'], False),
        ('UsOff', ['us'], True),
        ('Off', [], True),
    ]:
        site = {'urlMain': f'https://{name}.example', 'tags': tags, 'disabled': disabled}
        db.update_site(MaigretSite(name, site))

    assert set(db.ranked_sites_dict(tags=['us', 'disabled'])) == {'UsOn', 'UsOff'}
