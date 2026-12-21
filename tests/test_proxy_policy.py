"""--proxy-policy: when a proxy is used, and when a failed direct check retries.

`always` is the historical behaviour (every request through the proxy).
`retry` tries a direct connection first and falls back to the proxy on any
failure. `censorship` falls back only when the site answered with a censorship
page, which is the case a different egress point actually fixes.
"""

import logging

import pytest

from maigret.checking import (
    check_site_for_username,
    effective_proxy_policy,
    make_site_result,
    proxy_retry_wanted,
)
from maigret.result import MaigretCheckStatus
from maigret.sites import MaigretSite

CLAIMED_PAGE = ('profile-card', 200, None)
FORBIDDEN = ('', 403, None)
CENSORED = ('<title>Доступ ограничен</title>', 403, None)


class FakeChecker:
    """A checker that answers with canned responses and records its use."""

    def __init__(self, responses, label, calls):
        self.responses = list(responses)
        self.label = label
        self.calls = calls
        self.url = None
        self.headers = {}
        self.allow_redirects = True
        self.timeout = 5
        self.method = 'get'
        self.payload = None

    def prepare(self, **kwargs):
        self.url = kwargs.get('url', self.url)
        self.headers = kwargs.get('headers', self.headers)
        self.allow_redirects = kwargs.get('allow_redirects', self.allow_redirects)
        self.timeout = kwargs.get('timeout', self.timeout)
        self.method = kwargs.get('method', self.method)
        self.payload = kwargs.get('payload', self.payload)

    async def check(self):
        self.calls.append(self.label)
        index = min(len(self.calls) - 1, len(self.responses) - 1)
        return self.responses[index]


class Notify:
    def update(self, *args, **kwargs):
        return None

    def finish(self):
        return None


def make_site(**overrides):
    data = {
        'url': 'https://example.test/{username}',
        'urlMain': 'https://example.test',
        'checkType': 'message',
        'presenseStrs': ['profile-card'],
        'absenceStrs': ['no such member'],
        'usernameClaimed': 'alice',
        'usernameUnclaimed': 'missing',
    }
    data.update(overrides)
    return MaigretSite('Loopback', data)


def make_options(direct_responses, proxied_responses, policy='retry'):
    calls = []

    def factory(responses, label):
        def build():
            return FakeChecker(responses, label, calls)

        return build

    options = {
        'cookies': None,
        'curl_cookie_jar': None,
        'checkers': {
            '': factory(proxied_responses, 'proxied'),
            'tor': factory([], 'tor'),
            'dns': factory([], 'dns'),
            'i2p': factory([], 'i2p'),
        },
        'direct_checker': factory(direct_responses, 'direct'),
        'parsing': False,
        'enrich': False,
        'enrich_requests': 0,
        'timeout': 5,
        'id_type': 'username',
        'forced': True,
        'cloudflare_bypass': None,
        'proxy': 'http://127.0.0.1:9',
        'proxy_policy': policy,
    }
    return options, calls


async def run_check(site, options):
    name, result = await check_site_for_username(
        site, 'alice', options, logging.getLogger(__name__), Notify()
    )
    assert name == 'Loopback'
    return result


@pytest.mark.asyncio
async def test_retry_policy_falls_back_to_the_proxy():
    options, calls = make_options([FORBIDDEN], [CLAIMED_PAGE], policy='retry')
    result = await run_check(make_site(), options)

    assert result['status'].status == MaigretCheckStatus.CLAIMED
    assert result.get('proxy_retry') is True
    assert calls == ['direct', 'proxied']


@pytest.mark.asyncio
async def test_always_policy_never_goes_direct():
    options, calls = make_options([FORBIDDEN], [CLAIMED_PAGE], policy='always')
    result = await run_check(make_site(), options)

    assert result['status'].status == MaigretCheckStatus.CLAIMED
    assert calls == ['proxied']


@pytest.mark.asyncio
async def test_censorship_policy_ignores_a_plain_block():
    options, calls = make_options([FORBIDDEN], [CLAIMED_PAGE], policy='censorship')
    result = await run_check(make_site(), options)

    assert result['status'].status == MaigretCheckStatus.UNKNOWN
    assert calls == ['direct']


@pytest.mark.asyncio
async def test_censorship_policy_retries_a_censorship_page():
    options, calls = make_options([CENSORED], [CLAIMED_PAGE], policy='censorship')
    result = await run_check(make_site(), options)

    assert result['status'].status == MaigretCheckStatus.CLAIMED
    assert calls == ['direct', 'proxied']


@pytest.mark.asyncio
async def test_site_entry_overrides_the_command_line_policy():
    options, calls = make_options([FORBIDDEN], [CLAIMED_PAGE], policy='retry')
    result = await run_check(make_site(proxyPolicy='always'), options)

    assert result['status'].status == MaigretCheckStatus.CLAIMED
    assert calls == ['proxied']


@pytest.mark.asyncio
async def test_without_a_proxy_the_policy_changes_nothing():
    # No proxy configured: retry/censorship have nothing to fall back to, so
    # the single default check runs exactly as with `always`.
    options, calls = make_options([FORBIDDEN], [CLAIMED_PAGE], policy='retry')
    options['proxy'] = None
    result = await run_check(make_site(), options)

    assert result['status'].status == MaigretCheckStatus.CLAIMED
    assert calls == ['proxied']


def test_effective_policy_falls_back_to_always():
    site = make_site()
    assert effective_proxy_policy(site, {'proxy_policy': 'retry'}) == 'retry'
    assert effective_proxy_policy(site, {'proxy_policy': 'nonsense'}) == 'always'
    assert effective_proxy_policy(site, {}) == 'always'
    assert (
        effective_proxy_policy(
            make_site(proxyPolicy='censorship'), {'proxy_policy': 'retry'}
        )
        == 'censorship'
    )


def test_proxy_retry_wanted_only_for_failures():
    claimed = {'status': type('S', (), {'status': MaigretCheckStatus.CLAIMED})()}
    assert proxy_retry_wanted(claimed, 'retry') is False
    assert proxy_retry_wanted({}, 'retry') is False


def test_tls_impersonation_sites_follow_the_same_policy():
    # Sites that need TLS impersonation use a different transport, and the
    # policy has to reach it too: direct first under retry/censorship.
    site = make_site(protection=['tls_fingerprint'])
    logger = logging.getLogger(__name__)

    direct_options, _ = make_options([], [], policy='retry')
    direct_options['direct_first'] = True
    direct = make_site_result(site, 'alice', direct_options, logger)
    assert direct['checker'].proxy is None

    proxied_options, _ = make_options([], [], policy='always')
    proxied = make_site_result(site, 'alice', proxied_options, logger)
    assert proxied['checker'].proxy == 'http://127.0.0.1:9'


def test_proxy_retry_flag_stays_out_of_the_json_report():
    # The flag explains a scan decision; it is not part of the report schema.
    from maigret.report import _result_for_json

    result = {
        'status': type('S', (), {'json': lambda self: {'status': 'Claimed'}})(),
        'proxy_retry': True,
        'username': 'alice',
    }
    assert 'proxy_retry' not in _result_for_json(result)


CHALLENGE = ('please complete the challenge', 403, None)


class PoppingChecker(FakeChecker):
    """Answers from its own queue, so both paths get their own sequence."""

    def __init__(self, responses, label, calls, default):
        super().__init__(responses, label, calls)
        self.default = default

    async def check(self):
        self.calls.append(self.label)
        return self.responses.pop(0) if self.responses else self.default


def make_queued_options(direct_responses, proxied_responses, policy='retry'):
    calls = []

    def factory(responses, label):
        def build():
            return PoppingChecker(list(responses), label, calls, CLAIMED_PAGE)

        return build

    options = {
        'cookies': None,
        'curl_cookie_jar': None,
        'checkers': {
            '': factory(proxied_responses, 'proxied'),
            'tor': factory([], 'tor'),
            'dns': factory([], 'dns'),
            'i2p': factory([], 'i2p'),
        },
        'direct_checker': factory(direct_responses, 'direct'),
        'parsing': False,
        'enrich': False,
        'enrich_requests': 0,
        'timeout': 5,
        'id_type': 'username',
        'forced': True,
        'cloudflare_bypass': None,
        'proxy': 'http://127.0.0.1:9',
        'proxy_policy': policy,
    }
    return options, calls


@pytest.mark.asyncio
async def test_a_challenge_served_to_the_proxy_is_activated_too(monkeypatch):
    """The proxied fallback must run the site's activation, not just re-send.

    A challenge page asks for a token before the site answers for a username.
    The direct attempt ran activation and still got a challenge, so the policy
    fell back to the proxy - and that response was processed straight, so the
    second challenge was read as the site's answer and the result went UNKNOWN.
    """
    activations = []

    class FakeActivator:
        async def wikimapia(self, site, logger, **kwargs):
            activations.append(kwargs.get('proxy'))

    monkeypatch.setattr('maigret.checking.ParsingActivator', FakeActivator)

    site = make_site(
        checkType='status_code', activation={'method': 'wikimapia', 'marks': ['challenge']}
    )
    options, calls = make_queued_options(
        direct_responses=[CHALLENGE, CHALLENGE],
        proxied_responses=[CHALLENGE, CLAIMED_PAGE],
    )

    result = await run_check(site, options)

    assert result['status'].status == MaigretCheckStatus.CLAIMED, result['status']
    assert result.get('proxy_retry') is True
    # one activation per path, and each follow-up request goes back out
    assert calls == ['direct', 'direct', 'proxied', 'proxied']
    assert len(activations) == 2


@pytest.mark.asyncio
async def test_enrichment_follows_the_route_that_answered(monkeypatch):
    # A site that only answers through the proxy: the follow-up requests for
    # the profile page and its ids must go the same way, or a censored site
    # comes back as a bare profile with nothing extracted.
    import maigret.checking as checking

    used = {}

    async def fake_mutations(checker, site, results_info, options, logger, query_notify=None):
        used['checker'] = checker

    monkeypatch.setattr(checking, 'run_url_mutations', fake_mutations)
    options, calls = make_options([CENSORED], [CLAIMED_PAGE], policy='censorship')
    options['enrich'] = True

    result = await run_check(make_site(), options)

    assert result['status'].status == MaigretCheckStatus.CLAIMED
    assert result.get('proxy_retry') is True
    assert used['checker'].label == 'proxied'
