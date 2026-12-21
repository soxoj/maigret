"""A site that refuses the check is not a broken entry.

--self-check compares what an entry claims with what the site answers. When
the site refuses the request itself (bot protection, a login wall, a rate
limiter, a censoring proxy) the check never ran, so the entry is unverified,
not wrong. Reporting those as issues is what a run from a datacenter address
looks like: every 403 turns into an alarm about an entry that is fine.
"""

import asyncio
import logging

import pytest

from maigret import checking
from maigret.checking import self_check_blocked, site_self_check
from maigret.errors import CheckError
from maigret.sites import MaigretDatabase, MaigretSite


def make_submitter(db):
    from unittest.mock import MagicMock

    from maigret.settings import Settings
    from maigret.submit import Submitter

    settings = Settings()
    settings.load()
    args = MagicMock(cookie_file="", proxy=None, verbose=False, timeout=10)
    args.dns_resolver = 'async'
    return Submitter(db, settings, logging.getLogger(__name__), args)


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


async def run_check(site):
    return await site_self_check(
        site,
        logging.getLogger(__name__),
        asyncio.Semaphore(1),
        MaigretDatabase(),
        silent=True,
        probes=0,
    )


@pytest.mark.asyncio
async def test_a_bot_protected_site_is_blocked_not_broken(httpserver):
    httpserver.expect_request('/alice').respond_with_data('Forbidden', status=403)
    httpserver.expect_request('/missing').respond_with_data('Forbidden', status=403)

    changes = await run_check(make_site(httpserver.url_for('/{username}')))

    assert changes['issues'] == []
    assert len(changes['blocked']) == 2
    assert all('Access denied' in reason for reason in changes['blocked'])
    assert changes['disabled'] is False


@pytest.mark.asyncio
async def test_a_rate_limited_site_is_blocked_not_broken(httpserver):
    httpserver.expect_request('/alice').respond_with_data(
        'slow down', status=429, headers={'Retry-After': '0'}
    )
    httpserver.expect_request('/missing').respond_with_data(
        'slow down', status=429, headers={'Retry-After': '0'}
    )

    changes = await run_check(make_site(httpserver.url_for('/{username}')))

    assert changes['issues'] == []
    assert all('Rate limited' in reason for reason in changes['blocked'])


@pytest.mark.asyncio
async def test_a_wrong_entry_is_still_an_issue(httpserver):
    # the recorded claimed name is not found: the site answered, the entry is wrong
    httpserver.expect_request('/alice').respond_with_data('no such member', status=200)
    httpserver.expect_request('/missing').respond_with_data(
        'no such member', status=200
    )

    changes = await run_check(make_site(httpserver.url_for('/{username}')))

    assert changes['blocked'] == []
    assert changes['issues']
    assert any('not detected as claimed' in issue for issue in changes['issues'])


def test_only_refusals_count_as_blocked():
    assert self_check_blocked(CheckError('Access denied', '403 status code'))
    assert self_check_blocked(CheckError('Bot protection', 'Cloudflare'))
    assert self_check_blocked(CheckError('Captcha', 'Google'))
    assert self_check_blocked(CheckError('Rate limited', '429 status code'))
    # a wrong page or a broken response is the entry's problem, not a refusal
    assert self_check_blocked(CheckError('Site-specific', 'profile is gone')) is None
    assert self_check_blocked(CheckError('Unexpected', 'boom')) is None
    assert self_check_blocked(None) is None


@pytest.mark.asyncio
async def test_a_blocked_control_does_not_become_a_false_positive_verdict(
    httpserver, monkeypatch
):
    """The probe must not judge an entry whose baseline pair never ran.

    The claimed control is refused (403), so the pair was never compared. A
    probe that answers CLAIMED then used to turn "unverified" into "this entry
    claims every name", which is a verdict the evidence does not support - and
    with auto-disable on, it disabled the entry.
    """
    httpserver.expect_request('/alice').respond_with_data('Forbidden', status=403)
    httpserver.expect_request('/missing').respond_with_data(
        'no such member', status=200
    )
    httpserver.expect_request('/probeone').respond_with_data(
        'profile-card', status=200
    )
    monkeypatch.setattr(
        checking, 'make_probe_usernames', lambda count, **kwargs: ['probeone']
    )

    changes = await site_self_check(
        make_site(httpserver.url_for('/{username}')),
        logging.getLogger(__name__),
        asyncio.Semaphore(1),
        MaigretDatabase(),
        silent=True,
        auto_disable=True,
        probes=1,
    )

    assert changes['blocked'], 'the refusal should be reported'
    assert changes['issues'] == []
    assert changes['false_positives'] == []
    assert changes['disabled'] is False
    # the probe never ran: there was nothing verified to probe
    assert '/probeone' not in [request.path for request, _ in httpserver.log]


@pytest.mark.asyncio
async def test_submit_refuses_an_entry_whose_check_was_refused(httpserver):
    """A refused check is not a passed one in --submit either.

    Once a refusal stopped counting as an issue, an entry whose site answered
    403 to everything reached the submitter as "no issues" and was added, even
    though nothing about it had been verified.
    """
    httpserver.expect_request('/alice').respond_with_data('Forbidden', status=403)
    httpserver.expect_request('/missing').respond_with_data('Forbidden', status=403)

    submitter = make_submitter(MaigretDatabase())
    result = await submitter.add_site(make_site(httpserver.url_for('/{username}')))

    assert result == {'valid': False, 'reason': 'blocked'}
    assert submitter.db.sites_dict == {}


@pytest.mark.asyncio
async def test_submit_refuses_an_entry_the_probe_could_not_check(
    httpserver, monkeypatch
):
    """A pair that passes but a probe that never ran is not a verified entry.

    The recorded controls answer correctly, then the fresh-name probe is
    refused. Nothing shows the check tells names apart, so the submitter must
    not save the entry on the strength of the pair alone.
    """
    httpserver.expect_request('/alice').respond_with_data('profile-card', status=200)
    httpserver.expect_request('/missing').respond_with_data(
        'no such member', status=200
    )
    httpserver.expect_request('/probeone').respond_with_data('Forbidden', status=403)
    monkeypatch.setattr(
        checking, 'make_probe_usernames', lambda count, **kwargs: ['probeone']
    )

    db = MaigretDatabase()
    submitter = make_submitter(db)
    result = await submitter.add_site(make_site(httpserver.url_for('/{username}')))

    assert result == {'valid': False, 'reason': 'not_probed'}
    assert db.sites_dict == {}
