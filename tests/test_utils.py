"""Maigret utils test functions"""

import io
import itertools
import re

import pytest
from markupsafe import Markup

from maigret.utils import (
    CaseConverter,
    read_input_file,
    is_country_tag,
    enrich_link_str,
    URLMatcher,
    get_dict_ascii_tree,
    get_match_ratio,
    is_plausible_username,
)


def test_case_convert_camel_to_snake():
    a = 'SnakeCasedString'
    b = CaseConverter.camel_to_snake(a)

    assert b == 'snake_cased_string'


def test_case_convert_snake_to_camel():
    a = 'camel_cased_string'
    b = CaseConverter.snake_to_camel(a)

    assert b == 'camelCasedString'


def test_case_convert_snake_to_title():
    a = 'camel_cased_string'
    b = CaseConverter.snake_to_title(a)

    assert b == 'Camel cased string'


def test_case_convert_camel_with_digits_to_snake():
    a = 'ignore403'
    b = CaseConverter.camel_to_snake(a)

    assert b == 'ignore403'


def test_is_country_tag():
    assert is_country_tag('ru') is True
    assert is_country_tag('FR') is True

    assert is_country_tag('a1') is False
    assert is_country_tag('dating') is False

    assert is_country_tag('global') is True


def test_is_country_tag_field_names_are_not_country_codes():
    """The field names 'country' and 'locale' must not be mistaken for ISO codes.

    generate_report_context iterates ids_data and for keys 'country'/'locale'
    decides whether to use direct alpha_2 lookup (is_country_tag(v)) or fuzzy
    search. A previous bug passed the key name k instead of the value v, so
    is_country_tag('country') was always False and the direct lookup path was
    dead code.
    """
    assert is_country_tag('country') is False
    assert is_country_tag('locale') is False
    # Values that should trigger the direct lookup
    assert is_country_tag('US') is True
    assert is_country_tag('ru') is True


def test_enrich_link_str():
    assert enrich_link_str('test') == 'test'
    # A www. value needs a scheme in the href, or the browser resolves it
    # against the report file and looks for a local path named after the host.
    assert (
        enrich_link_str(' www.flickr.com/photos/alexaimephotography/')
        == '<a class="auto-link" href="https://www.flickr.com/photos/alexaimephotography/">www.flickr.com/photos/alexaimephotography/</a>'
    )
    # Schemes and hosts are case-insensitive, so these are links too.
    assert (
        enrich_link_str('WWW.Example.com/Alice')
        == '<a class="auto-link" href="https://WWW.Example.com/Alice">WWW.Example.com/Alice</a>'
    )
    assert (
        enrich_link_str('HTTPS://example.com/Alice')
        == '<a class="auto-link" href="HTTPS://example.com/Alice">HTTPS://example.com/Alice</a>'
    )
    # Merely starting with the letters http does not make a value a link.
    assert enrich_link_str('httpfoo//example.com') == 'httpfoo//example.com'


def test_enrich_link_str_escapes_payload():
    # markup inside a link must be escaped while the <a> wrapper is preserved
    payload = 'http://evil.example/"><img src=x onerror=alert(1)>'
    result = enrich_link_str(payload)

    assert isinstance(result, Markup)
    assert '<img' not in result
    assert '&lt;img' in result
    assert '"><img' not in result
    assert result.startswith('<a class="auto-link" href="')


def test_enrich_link_str_non_link_is_plain_str():
    # non-link values stay plain str so template autoescaping neutralizes them
    payload = '<script>alert(1)</script>'
    result = enrich_link_str(payload)

    assert not isinstance(result, Markup)
    assert result == payload


def test_url_extract_main_part_negative():
    url_main_part = 'None'
    assert URLMatcher.extract_main_part(url_main_part) == ''


def test_url_extract_main_part():
    url_main_part = 'flickr.com/photos/alexaimephotography'

    parts = [
        ['http://', 'https://'],
        ['www.', ''],
        [url_main_part],
        ['/', ''],
    ]

    url_regexp = re.compile(r'^https?://(www\.)?flickr.com/photos/(.+?)$')
    # combine parts variations
    for url_parts in itertools.product(*parts):
        url = ''.join(url_parts)
        # ensure all combinations give valid main part
        assert URLMatcher.extract_main_part(url) == url_main_part
        assert not url_regexp.match(url) is None


def test_url_extract_main_part_keeps_host_starting_with_prefix_letters():
    # The optional (www.|m.)? group must only strip the literal 'www.'/'m.'
    # subdomain prefixes. With unescaped dots it instead ate the first
    # character(s) of any host starting with 'm'/'www' (e.g. medium.com).
    assert URLMatcher.extract_main_part('https://medium.com/alice') == 'medium.com/alice'
    assert URLMatcher.extract_main_part('https://myspace.com/bob') == 'myspace.com/bob'
    # genuine mobile/web subdomain prefixes are still stripped
    assert URLMatcher.extract_main_part('https://m.wikipedia.org/wiki/Foo') == 'wikipedia.org/wiki/Foo'
    assert URLMatcher.extract_main_part('https://www.flickr.com/photos/x') == 'flickr.com/photos/x'


def test_url_make_profile_url_regexp():
    url_main_part = 'flickr.com/photos/{username}'

    parts = [
        ['http://', 'https://'],
        ['www.', ''],
        [url_main_part],
        ['/', ''],
    ]

    # combine parts variations
    for url_parts in itertools.product(*parts):
        url = ''.join(url_parts)
        # ensure all combinations match pattern
        assert (
            URLMatcher.make_profile_url_regexp(url).pattern
            == r'^https?://(www\.|m\.)?flickr\.com/photos/(?P<_maigret_username>.+?)/?(?:[?#].*)?$'
        )


def test_url_make_profile_url_regexp_allows_slash_query_and_fragment():
    # With a username regexp, a trailing slash or a query string used to make
    # the profile link not match at all; without one, the query string ended
    # up in the extracted username.
    strict = URLMatcher.make_profile_url_regexp(
        'https://github.com/{username}', '^[a-zA-Z0-9-]+$'
    )
    loose = URLMatcher.make_profile_url_regexp('https://site.com/u/{username}')

    for url in [
        'https://github.com/soxoj',
        'https://github.com/soxoj/',
        'https://github.com/soxoj?tab=repositories',
        'https://www.github.com/soxoj/#readme',
    ]:
        match = strict.match(url)
        assert match is not None, url
        assert match.group(URLMatcher.USERNAME_GROUP) == 'soxoj'

    for url in [
        'https://site.com/u/bob',
        'https://site.com/u/bob?ref=share',
        'https://site.com/u/bob#posts',
    ]:
        match = loose.match(url)
        assert match.group(URLMatcher.USERNAME_GROUP) == 'bob', url

    # characters the username regexp rejects still do not match
    assert strict.match('https://github.com/so_xoj') is None


def test_get_dict_ascii_tree():
    data = {
        'uid': 'dXJpOm5vZGU6VXNlcjoyNjQwMzQxNQ==',
        'legacy_id': '26403415',
        'username': 'alexaimephotographycars',
        'name': 'Alex Aimé',
        'links': "['www.instagram.com/street.reality.photography/']",
        'created_at': '2018-05-04T10:17:01.000+0000',
        'image': 'https://drscdn.500px.org/user_avatar/26403415/q%3D85_w%3D300_h%3D300/v2?webp=true&v=2&sig=0235678a4f7b65e007e864033ebfaf5ef6d87fad34f80a8639d985320c20fe3b',
        'image_bg': 'https://drscdn.500px.org/user_cover/26403415/q%3D65_m%3D2048/v2?webp=true&v=1&sig=bea411fb158391a4fdad498874ff17088f91257e59dfb376ff67e3a44c3a4201',
        'website': 'www.instagram.com/street.reality.photography/',
        'facebook_link': ' www.instagram.com/street.reality.photography/',
        'instagram_username': 'Street.Reality.Photography',
        'twitter_username': 'Alexaimephotogr',
    }

    ascii_tree = get_dict_ascii_tree(data.items(), prepend=" ")

    assert (
        ascii_tree
        == """
 ├─uid: dXJpOm5vZGU6VXNlcjoyNjQwMzQxNQ==
 ├─legacy_id: 26403415
 ├─username: alexaimephotographycars
 ├─name: Alex Aimé
 ├─links: 
 │ └─ www.instagram.com/street.reality.photography/
 ├─created_at: 2018-05-04T10:17:01.000+0000
 ├─image: https://drscdn.500px.org/user_avatar/26403415/q%3D85_w%3D300_h%3D300/v2?webp=true&v=2&sig=0235678a4f7b65e007e864033ebfaf5ef6d87fad34f80a8639d985320c20fe3b
 ├─image_bg: https://drscdn.500px.org/user_cover/26403415/q%3D65_m%3D2048/v2?webp=true&v=1&sig=bea411fb158391a4fdad498874ff17088f91257e59dfb376ff67e3a44c3a4201
 ├─website: www.instagram.com/street.reality.photography/
 ├─facebook_link:  www.instagram.com/street.reality.photography/
 ├─instagram_username: Street.Reality.Photography
 └─twitter_username: Alexaimephotogr"""
    )


def test_get_dict_ascii_tree_handles_non_string_values():
    assert get_dict_ascii_tree([('uid', 42)], new_line=False) == '└─uid: 42'


def test_get_dict_ascii_tree_expands_list_with_an_apostrophe():
    # repr() switches to double quotes for an item that holds an apostrophe
    aliases = ["Sinead O'Connor", 'shuhada']
    assert (
        get_dict_ascii_tree([('aliases', str(aliases))], new_line=False)
        == "└─aliases: \n   ├─ Sinead O'Connor\n   └─ shuhada"
    )


@pytest.mark.parametrize(
    'bio',
    [
        "['90s kid",
        "['a'] or ['b']",
        "['a'], ['b']",
        "['a', {['b']}]",
    ],
)
def test_get_dict_ascii_tree_keeps_text_that_is_not_a_list(bio):
    assert get_dict_ascii_tree([('bio', bio)], new_line=False) == f'└─bio: {bio}'


def test_get_match_ratio():
    fun = get_match_ratio(["test", "maigret", "username"])

    assert fun("test") == 1


# Regression tests for #1403 — Gravatar URL leaking into next-iteration username.
# Extractor schemes occasionally store URLs/emails under '*_username' keys; without
# validation these were fed back into the search loop and produced cascades of false
# errors. See maigret/utils.py::is_plausible_username.
def test_is_plausible_username_accepts_bare_usernames():
    assert is_plausible_username("alice")
    assert is_plausible_username("alice.bob")
    assert is_plausible_username("alice_bob-42")
    assert is_plausible_username("Алиса")


def test_is_plausible_username_rejects_urls():
    assert not is_plausible_username("https://gravatar.com/alice")
    assert not is_plausible_username("http://example.com/user/alice")
    assert not is_plausible_username("//example.com/alice")
    assert not is_plausible_username("www.facebook.com/zuck")


def test_is_plausible_username_accepts_http_prefixed_handles():
    """Don't over-match: bare names that just happen to start with 'http' or 'www'
    are legitimate (e.g. the httpie CLI maintainer's handle)."""
    assert is_plausible_username("httpie")
    assert is_plausible_username("http_user")
    assert is_plausible_username("wwwsuperstar")


def test_is_plausible_username_rejects_path_like():
    assert not is_plausible_username("user/alice")
    assert not is_plausible_username("alice/")


def test_is_plausible_username_rejects_emails():
    assert not is_plausible_username("alice@example.com")
    assert not is_plausible_username("user@maigret.io")


def test_is_plausible_username_rejects_whitespace_and_empty():
    assert not is_plausible_username("")
    assert not is_plausible_username("   ")
    assert not is_plausible_username("alice bob")
    assert not is_plausible_username("alice\nbob")


def test_is_plausible_username_rejects_non_strings():
    assert not is_plausible_username(None)
    assert not is_plausible_username(42)
    assert not is_plausible_username(["alice"])


def test_get_dict_ascii_tree_new_line_false_strips_leading_newline():
    # new_line=False must drop the leading newline. It used to be a no-op
    # because the parameter was shadowed by the horizontal box-drawing glyph.
    items = [('a', '1'), ('b', '2')]
    with_nl = get_dict_ascii_tree(items)
    without_nl = get_dict_ascii_tree(items, new_line=False)

    assert with_nl.startswith('\n')
    assert not without_nl.startswith('\n')
    # Only the leading newline differs; the tree content is identical.
    assert with_nl[1:] == without_nl


SUPPORTED_IDS = ("username", "vk_id", "gaia_id", "steam_id")


def test_read_input_file(tmp_path):
    names = tmp_path / "names.txt"
    names.write_text(
        "john\n\n# a comment\n  jsmith  \n   \njohn.smith\n", encoding="utf-8"
    )

    assert read_input_file(str(names), SUPPORTED_IDS) == [
        ("john", None),
        ("jsmith", None),
        ("john.smith", None),
    ]


def test_read_input_file_with_id_types(tmp_path):
    names = tmp_path / "ids.txt"
    names.write_text("john\nvk_id:12345\ngaia_id: 109876 \n", encoding="utf-8")

    assert read_input_file(str(names), SUPPORTED_IDS) == [
        ("john", None),
        ("12345", "vk_id"),
        ("109876", "gaia_id"),
    ]


def test_read_input_file_keeps_values_with_colons(tmp_path):
    names = tmp_path / "ids.txt"
    names.write_text("https://vk.com/id1\nnick:name\n", encoding="utf-8")

    assert read_input_file(str(names), SUPPORTED_IDS) == [
        ("https://vk.com/id1", None),
        ("nick:name", None),
    ]


def test_read_input_file_warns_on_a_misspelled_id_type(tmp_path, capsys):
    names = tmp_path / "ids.txt"
    names.write_text("vkid:12345\n", encoding="utf-8")

    assert read_input_file(str(names), SUPPORTED_IDS) == [("vkid:12345", None)]
    assert "Unknown id type 'vkid'" in capsys.readouterr().err


def test_read_input_file_stdin(monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO("john\n# skip\nvk_id:1\n"))

    assert read_input_file("-", SUPPORTED_IDS) == [("john", None), ("1", "vk_id")]


def test_read_input_file_does_not_warn_on_empty_value_for_known_id_type(tmp_path, capsys):
    names = tmp_path / "ids.txt"
    names.write_text("vk_id:\n", encoding="utf-8")

    assert read_input_file(str(names), SUPPORTED_IDS) == [("vk_id:", None)]
    assert capsys.readouterr().err == ""


def test_url_regexp_prefix_style_username_regexp():
    """regexCheck is applied with re.search, so '^[^0-9]' only constrains the first
    character. Detecting a username from a link must not cut it down to that one."""
    regexp = URLMatcher.make_profile_url_regexp(
        'http://www.example.ru/forum/user/{username}/', '^[^0-9]'
    )
    match = regexp.match('http://www.example.ru/forum/user/lisa/')
    assert match and match.group(URLMatcher.USERNAME_GROUP) == 'lisa'
    assert not regexp.match('http://www.example.ru/forum/user/9lisa/')
    # the username still stops at the next path part, query or fragment
    match = regexp.match('http://www.example.ru/forum/user/lisa?tab=1')
    assert match and match.group(URLMatcher.USERNAME_GROUP) == 'lisa'
    assert not regexp.match('http://www.example.ru/forum/user/lisa/posts')


def test_url_regexp_unanchored_username_regexp():
    regexp = URLMatcher.make_profile_url_regexp(
        'https://example.com/{username}', r'\w{4,32}'
    )
    match = regexp.match('https://example.com/john.doe')
    assert match and match.group(URLMatcher.USERNAME_GROUP) == 'john.doe'
    assert not regexp.match('https://example.com/j.d')
    assert not regexp.match('https://example.com/john/posts')


def test_url_regexp_fully_anchored_username_regexp_is_unchanged():
    regexp = URLMatcher.make_profile_url_regexp(
        'https://example.com/{username}', '^[a-z]{3}$'
    )
    assert regexp.match('https://example.com/abc')
    assert not regexp.match('https://example.com/abcd')


def test_split_tag_list_strips_spaces_and_empty_entries():
    from maigret.utils import split_tag_list

    assert split_tag_list('photo, music ,,') == ['photo', 'music']


def test_split_tag_list_keeps_order_and_drops_repeats():
    from maigret.utils import split_tag_list

    assert split_tag_list('c,a,b,a,c') == ['c', 'a', 'b']


def test_split_tag_list_only_separators_is_empty():
    from maigret.utils import split_tag_list

    assert split_tag_list(' , ,') == []


def test_report_filename_part_replaces_unsafe_characters():
    from maigret.utils import report_filename_part

    assert report_filename_part('alice') == 'alice'
    assert report_filename_part('a/b\\c') == 'a_b_c'
    assert report_filename_part('a:b*c?d"e<f>g|h') == 'a_b_c_d_e_f_g_h'
    assert report_filename_part('a\x00b\nc') == 'a_b_c'
    assert report_filename_part('..') == '..'


def test_report_filename_part_shortens_long_names_without_collisions():
    from maigret.utils import report_filename_part

    first = report_filename_part('a' * 300)
    second = report_filename_part('a' * 299 + 'b')
    assert len(first.encode()) <= 100 and len(second.encode()) <= 100
    assert first != second
    assert first == report_filename_part('a' * 300)
    # multi-byte characters are cut on a character boundary
    assert len(report_filename_part('ж' * 300).encode()) <= 100
