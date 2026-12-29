"""--parse of a profile URL must search the username written in that URL.

socid_extractor reads a GitHub profile through the GitHub API, which does not
return the login. --parse https://github.com/torvalds printed the profile
data and then ended with "No usernames to check, exiting."
"""

import logging

import pytest


async def run_parse(monkeypatch, tmp_path, parse_url, page_ids, extra_argv=()):
    from maigret import maigret as cli

    searched = []

    def fake_extract(url, logger, timeout=5, proxy=None):
        return dict(page_ids)

    async def fake_search(username, site_dict, *args, **kwargs):
        searched.append(username)
        return {}

    monkeypatch.setattr(cli, 'extract_ids_from_page', fake_extract)
    monkeypatch.setattr(cli, 'maigret', fake_search)
    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        'sys.argv',
        [
            'maigret',
            '--parse',
            parse_url,
            '--site',
            'GitHub',
            '--no-autoupdate',
            '--no-color',
            '--no-progressbar',
            *extra_argv,
        ],
    )
    try:
        await cli.main()
    except SystemExit:
        pass
    return searched


@pytest.mark.asyncio
async def test_parse_github_profile_url_searches_username_from_url(
    tmp_path, monkeypatch
):
    searched = await run_parse(monkeypatch, tmp_path, 'https://github.com/torvalds', {})
    assert 'torvalds' in searched


@pytest.mark.asyncio
async def test_parse_keeps_ids_found_in_the_page(tmp_path, monkeypatch):
    searched = await run_parse(
        monkeypatch,
        tmp_path,
        'https://github.com/torvalds',
        {'12345': 'gaia_id'},
    )
    assert 'torvalds' in searched
    assert '12345' in searched


@pytest.mark.asyncio
async def test_parse_url_without_profile_username_adds_nothing(tmp_path, monkeypatch):
    searched = await run_parse(
        monkeypatch,
        tmp_path,
        'https://github.com/torvalds/linux',
        {'emily': 'username'},
    )
    assert searched == ['emily']


@pytest.mark.asyncio
async def test_parse_does_not_search_url_username_twice(tmp_path, monkeypatch):
    searched = await run_parse(
        monkeypatch,
        tmp_path,
        'https://github.com/torvalds',
        {'torvalds': 'username'},
    )
    assert searched == ['torvalds']


@pytest.mark.asyncio
async def test_parse_facebook_profile_php_does_not_search_script_name(
    tmp_path, monkeypatch
):
    # facebook.com/profile.php?id=4 names the account in the query. The
    # Facebook pattern reads the path, so "profile.php" must not be searched.
    searched = await run_parse(
        monkeypatch,
        tmp_path,
        "https://www.facebook.com/profile.php?id=4",
        {"emily": "username"},
    )
    assert "profile.php" not in searched
    assert searched == ["emily"]


@pytest.mark.asyncio
async def test_parse_facebook_vanity_url_still_searches_username(
    tmp_path, monkeypatch
):
    searched = await run_parse(
        monkeypatch, tmp_path, "https://www.facebook.com/zuck", {}
    )
    assert "zuck" in searched
