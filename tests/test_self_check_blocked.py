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

from maigret.checking import self_check_blocked, site_self_check
from maigret.errors import CheckError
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
