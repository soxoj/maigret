"""A hand-edited or old web_settings.json must not break every search."""
import json

import pytest

import maigret.web.app as web_app_module


@pytest.fixture
def settings_file(tmp_path, monkeypatch):
    path = tmp_path / 'web_settings.json'
    monkeypatch.setitem(web_app_module.app.config, 'SETTINGS_FILE', str(path))
    return path


def _load(settings_file, payload):
    settings_file.write_text(json.dumps(payload), encoding='utf-8')
    return web_app_module.load_settings()


@pytest.mark.parametrize(
    "key, bad",
    [
        ('timeout', 'abc'),
        ('timeout', None),
        ('timeout', True),
        ('timeout', 0),
        ('timeout', -3),
        ('timeout', [5]),
        ('top_sites', 'x'),
        ('top_sites', 0),
        ('top_sites', False),
        ('timeout', '\u00b2'),       # str.isdigit() is true, int() is not happy
        ('proxy', None),
        ('tags', None),
        ('permute', 'maybe'),
    ],
)
def test_wrong_typed_value_falls_back_to_the_default(settings_file, key, bad):
    settings = _load(settings_file, {key: bad})
    assert settings[key] == web_app_module.DEFAULT_SETTINGS[key]


def test_good_values_and_other_keys_still_apply(settings_file):
    settings = _load(
        settings_file,
        {'timeout': 'abc', 'top_sites': 50, 'tags': ['social'], 'proxy': 'socks5://127.0.0.1:1080',
         'permute': True},
    )
    assert settings['timeout'] == web_app_module.DEFAULT_SETTINGS['timeout']
    assert settings['top_sites'] == 50
    assert settings['tags'] == ['social']
    assert settings['proxy'] == 'socks5://127.0.0.1:1080'
    assert settings['permute'] is True


def test_whole_float_timeout_is_accepted_and_inf_is_not(settings_file):
    assert _load(settings_file, {'timeout': 15.0})['timeout'] == 15.0
    assert _load(settings_file, {'timeout': 1e999})['timeout'] == web_app_module.DEFAULT_SETTINGS['timeout']


def test_unknown_keys_are_dropped(settings_file):
    assert 'cloudflare' not in _load(settings_file, {'cloudflare': True, 'timeout': 20})


def test_search_options_are_usable_with_a_corrupt_file(settings_file):
    settings_file.write_text(json.dumps({'timeout': 'abc', 'top_sites': 'x', 'tags': 'social'}))
    options = web_app_module.parse_search_options({})
    assert int(options['timeout']) >= 1
    assert int(options['top_sites']) >= 1
    assert options['tags'] == ['social']


@pytest.mark.parametrize(
    'key, saved, expected',
    [
        ('site_list', 'GitHub, Reddit', ['GitHub', 'Reddit']),
        ('tags', 'social', ['social']),    # not one character at a time
        ('excluded_tags', ['nsfw', 5], ['nsfw', '5']),
        ('disable_recursive_search', 1, True),
        ('disable_extracting', 'true', True),
        ('with_domains', 0, False),
        ('permute', 'no', False),          # a non-empty string is truthy
    ],
)
def test_value_with_a_clear_meaning_is_converted(settings_file, key, saved, expected):
    assert _load(settings_file, {key: saved})[key] == expected


@pytest.mark.parametrize(
    'key, bad',
    [
        ('proxy', ['socks5://user:secret@127.0.0.1:1080']),
        ('tor_proxy', {'url': 'socks5://user:secret@127.0.0.1:9050'}),
        ('i2p_proxy', 5),
        ('site_list', {'GitHub': True}),
        ('tags', 5),
    ],
)
def test_unusable_restriction_is_not_lifted(settings_file, caplog, key, bad):
    """The default would mean a direct connection or a search on every site."""
    assert _load(settings_file, {key: bad})[key] == bad
    assert key in caplog.text
    assert 'secret' not in caplog.text
