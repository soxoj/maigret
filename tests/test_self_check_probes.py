"""The random-username probe: a check that answers CLAIMED for every name.

`--self-check` compares the two names recorded in an entry. A check that
reports a profile for any username still passes that comparison whenever the
recorded unclaimed name is special-cased or answered from a cache, so the
probe checks a name no entry has ever used.
"""

import asyncio
import logging
import re

import pytest

from maigret import checking
from maigret.checking import make_probe_usernames, self_check, site_self_check
from maigret.sites import MaigretDatabase, MaigretSite


def make_site(url, **overrides):
    data = {
        'url': url,
        'urlMain': url.split('/{username}')[0] + '/',
        'checkType': 'message',
        'presenseStrs': ['profile-card'],
        'absenceStrs': ['no such member'],
        'usernameClaimed': 'alice',
        'usernameUnclaimed': 'missing',
    }
    data.update(overrides)
    return MaigretSite('Loopback', data)


def fixed_probes(monkeypatch, names):
    monkeypatch.setattr(
        checking, 'make_probe_usernames', lambda count, **kwargs: list(names)[:count]
    )


def test_probe_names_are_fresh_and_well_formed():
    names = make_probe_usernames(20)
    assert len(names) == 20
    assert len(set(names)) == 20
    for name in names:
        assert re.fullmatch(r'[a-z][a-z0-9]{7}', name), name


def test_probe_names_never_reuse_a_recorded_name():
    names = make_probe_usernames(
        20, avoid=('noonewouldeverusethis7', 'alice'), length=22
    )
    assert 'noonewouldeverusethis7' not in names
    assert 'alice' not in names


def test_probe_names_follow_the_site_pattern():
    names = make_probe_usernames(5, regex_check=r'^[a-z0-9]{5,12}$')
    assert len(names) == 5
    # A pattern no generated name can satisfy returns nothing, so the caller
    # reports "no probe" instead of silently passing the entry.
    assert make_probe_usernames(5, regex_check=r'^[A-Z]{3}$') == []


@pytest.mark.asyncio
async def test_probe_catches_a_check_that_claims_every_name(httpserver, monkeypatch):
    httpserver.expect_request('/alice').respond_with_data('profile-card', status=200)
    httpserver.expect_request('/missing').respond_with_data(
        'no such member', status=200
    )
    httpserver.expect_request('/probeone').respond_with_data('profile-card', status=200)
    fixed_probes(monkeypatch, ['probeone'])
    site = make_site(httpserver.url_for('/{username}'))
    db = MaigretDatabase()
    db.update_site(site)

    result = await site_self_check(
        site,
        logging.getLogger(__name__),
        asyncio.Semaphore(1),
        db,
        silent=True,
        auto_disable=True,
    )

    assert result['false_positives'] == ['probeone']
    assert any('probeone' in issue for issue in result['issues'])
    assert result['disabled'] is True
    assert {request.path for request, _ in httpserver.log} == {
        '/alice',
        '/missing',
        '/probeone',
    }


@pytest.mark.asyncio
async def test_probe_is_off_with_zero(httpserver, monkeypatch):
    httpserver.expect_request('/alice').respond_with_data('profile-card', status=200)
    httpserver.expect_request('/missing').respond_with_data(
        'no such member', status=200
    )
    fixed_probes(monkeypatch, ['probeone'])
    site = make_site(httpserver.url_for('/{username}'))
    db = MaigretDatabase()
    db.update_site(site)

    result = await site_self_check(
        site,
        logging.getLogger(__name__),
        asyncio.Semaphore(1),
        db,
        silent=True,
        auto_disable=True,
        probes=0,
    )

    assert result['false_positives'] == []
    assert result['issues'] == []
    assert result['disabled'] is False
    assert {request.path for request, _ in httpserver.log} == {'/alice', '/missing'}


@pytest.mark.asyncio
async def test_probe_errors_are_not_false_positives(httpserver, monkeypatch):
    httpserver.expect_request('/alice').respond_with_data('profile-card', status=200)
    httpserver.expect_request('/missing').respond_with_data(
        'no such member', status=200
    )
    httpserver.expect_request('/probeone').respond_with_data('boom', status=500)
    fixed_probes(monkeypatch, ['probeone'])
    site = make_site(httpserver.url_for('/{username}'))
    db = MaigretDatabase()
    db.update_site(site)

    result = await site_self_check(
        site,
        logging.getLogger(__name__),
        asyncio.Semaphore(1),
        db,
        silent=True,
        auto_disable=True,
    )

    assert result['false_positives'] == []
    assert result['issues'] == []
    assert result['disabled'] is False


@pytest.mark.asyncio
async def test_probe_skips_entries_that_already_failed(httpserver, monkeypatch):
    # The recorded unclaimed name is claimed too, so the pair already fails
    # and the probe would only add a request.
    httpserver.expect_request('/alice').respond_with_data('profile-card', status=200)
    httpserver.expect_request('/missing').respond_with_data('profile-card', status=200)
    fixed_probes(monkeypatch, ['probeone'])
    site = make_site(httpserver.url_for('/{username}'))
    db = MaigretDatabase()
    db.update_site(site)

    result = await site_self_check(
        site,
        logging.getLogger(__name__),
        asyncio.Semaphore(1),
        db,
        silent=True,
    )

    assert result['false_positives'] == []
    assert len(result['issues']) == 1
    assert {request.path for request, _ in httpserver.log} == {'/alice', '/missing'}


@pytest.mark.asyncio
async def test_self_check_reports_false_positive_sites(httpserver, monkeypatch):
    httpserver.expect_request('/alice').respond_with_data('profile-card', status=200)
    httpserver.expect_request('/missing').respond_with_data(
        'no such member', status=200
    )
    httpserver.expect_request('/probeone').respond_with_data('profile-card', status=200)
    fixed_probes(monkeypatch, ['probeone'])
    site = make_site(httpserver.url_for('/{username}'))
    db = MaigretDatabase()
    db.update_site(site)

    result = await self_check(
        db,
        {'Loopback': site},
        logging.getLogger(__name__),
        silent=True,
        no_progressbar=True,
    )

    assert result['false_positives'] == ['Loopback']
    assert result['total_issues'] == 1
    assert site.disabled is False


def make_submitter(db):
    from unittest.mock import MagicMock

    from maigret.settings import Settings
    from maigret.submit import Submitter

    settings = Settings()
    settings.load()
    args = MagicMock(cookie_file="", proxy=None, verbose=False, timeout=10)
    args.dns_resolver = 'async'
    return Submitter(db, settings, logging.getLogger(__name__), args)


@pytest.mark.asyncio
async def test_submit_refuses_an_entry_that_claims_any_name(httpserver, monkeypatch):
    # --submit used to accept this entry: the recorded pair looks right, and
    # only a fresh name shows the check answers CLAIMED for everything.
    httpserver.expect_request('/alice').respond_with_data('profile-card', status=200)
    httpserver.expect_request('/missing').respond_with_data(
        'no such member', status=200
    )
    httpserver.expect_request('/probeone').respond_with_data('profile-card', status=200)
    fixed_probes(monkeypatch, ['probeone'])
    site = make_site(httpserver.url_for('/{username}'))
    db = MaigretDatabase()
    submitter = make_submitter(db)

    # The recorded pair on its own passes, which is what --submit relied on.
    pair_only = await site_self_check(
        site,
        logging.getLogger(__name__),
        asyncio.Semaphore(1),
        db,
        silent=True,
        probes=0,
    )
    assert pair_only['issues'] == []
    assert pair_only['false_positives'] == []
    assert submitter.self_check_verdict(pair_only) == (True, '')

    result = await submitter.add_site(site)

    assert result == {'valid': False, 'reason': 'false_positive'}
    assert site.name not in db.sites_dict


@pytest.mark.asyncio
async def test_submit_still_accepts_a_healthy_entry(httpserver, monkeypatch):
    httpserver.expect_request('/alice').respond_with_data('profile-card', status=200)
    httpserver.expect_request('/missing').respond_with_data(
        'no such member', status=200
    )
    httpserver.expect_request('/probeone').respond_with_data(
        'no such member', status=200
    )
    fixed_probes(monkeypatch, ['probeone'])
    site = make_site(httpserver.url_for('/{username}'))
    db = MaigretDatabase()
    submitter = make_submitter(db)
    # The editing dialog asks for a field number; 0 finishes it.
    monkeypatch.setattr('builtins.input', lambda *a, **k: '0')

    result = await submitter.add_site(site)

    assert result == {'valid': True}
    assert 'Loopback' in db.sites_dict


@pytest.mark.asyncio
async def test_an_entry_no_name_can_be_generated_for_is_reported_as_not_probed(
    httpserver, monkeypatch
):
    # A pattern the generator cannot satisfy (uppercase only, a dot) leaves the
    # entry as unverified as it was: it must say so, not pass as checked.
    httpserver.expect_request('/alice').respond_with_data('profile-card', status=200)
    httpserver.expect_request('/missing').respond_with_data(
        'no such member', status=200
    )
    fixed_probes(monkeypatch, [])
    site = make_site(httpserver.url_for('/{username}'))
    db = MaigretDatabase()
    db.update_site(site)

    result = await site_self_check(
        site,
        logging.getLogger(__name__),
        asyncio.Semaphore(1),
        db,
        silent=True,
        auto_disable=True,
    )

    assert result['issues'] == []
    assert result['false_positives'] == []
    assert result['not_probed'] == ['the username pattern accepts no generated name']
    assert {request.path for request, _ in httpserver.log} == {'/alice', '/missing'}


@pytest.mark.asyncio
async def test_a_probe_the_site_refused_is_reported_as_not_probed(
    httpserver, monkeypatch
):
    httpserver.expect_request('/alice').respond_with_data('profile-card', status=200)
    httpserver.expect_request('/missing').respond_with_data(
        'no such member', status=200
    )
    httpserver.expect_request('/probeone').respond_with_data('boom', status=500)
    fixed_probes(monkeypatch, ['probeone'])
    site = make_site(httpserver.url_for('/{username}'))
    db = MaigretDatabase()
    db.update_site(site)

    result = await site_self_check(
        site,
        logging.getLogger(__name__),
        asyncio.Semaphore(1),
        db,
        silent=True,
        auto_disable=True,
    )

    assert result['false_positives'] == []
    assert result['not_probed'] == ['the site refused the probe request']
