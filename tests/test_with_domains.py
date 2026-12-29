"""`--with-domains` has to actually resolve the domains it documents.

The DNS entries in the site database are `protocol: dns` and carry no Alexa
rank, so any `--top-sites` slice dropped them and the documented
`maigret USER --with-domains` resolved nothing. They are now added after the
ranking, and the resolver asks for AAAA before it calls a name absent, because
an IPv6-only host has no A record and used to be reported as available.
"""

import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import aiodns
import pytest

from maigret import checking
from maigret import maigret as maigret_module
from maigret.result import MaigretCheckStatus
from maigret.sites import MaigretDatabase, MaigretSite


@pytest.fixture
def database():
    return MaigretDatabase().load_from_path('maigret/resources/data.json')


@pytest.fixture
def resolver(monkeypatch):
    stub = SimpleNamespace(query=AsyncMock(), close=AsyncMock())
    monkeypatch.setattr(checking.aiodns, "DNSResolver", lambda **kwargs: stub)
    return stub


def domain_site(name="Domain", url="{username}.example.test"):
    return MaigretSite(
        name,
        {
            "url": url,
            "protocol": "dns",
            "checkType": "status_code",
        },
    )


async def search(site_dict=None, retries=0, check_domains=True):
    return await checking.maigret(
        "synthetic",
        site_dict or {"Domain": domain_site()},
        logging.getLogger(__name__),
        query_notify=Mock(),
        no_progressbar=True,
        check_domains=check_domains,
        retries=retries,
        timeout=1,
    )


def dns_site_names(sites):
    return sorted(name for name, site in sites.items() if site.protocol == "dns")


def test_default_top_sites_slice_holds_no_dns_entries(database):
    """The premise: ranking alone never selects a domain entry."""
    sites = database.ranked_sites_dict(top=500, id_type="username")

    assert dns_site_names(sites) == []
    assert len(sites) >= 500


def test_with_domains_adds_every_dns_entry_of_the_id_type(database):
    sites = database.ranked_sites_dict(top=500, id_type="username")
    ranked_count = len(sites)

    database.add_domain_check_sites(sites, "username")

    assert dns_site_names(sites) == [
        "{username}.biz",
        "{username}.com",
        "{username}.ddns.net",
        "{username}.email",
        "{username}.guru",
        "{username}.me",
        "{username}.pro",
    ]
    # The HTTP sites of the slice are untouched.
    assert len(sites) == ranked_count + 7


def test_with_domains_does_not_duplicate_or_replace_existing_sites(database):
    sites = database.ranked_sites_dict(top=500, id_type="username")
    before = dict(sites)

    database.add_domain_check_sites(sites, "username")
    database.add_domain_check_sites(sites, "username")

    for name, site in before.items():
        assert sites[name] is site


def test_with_domains_keeps_disabled_entries_out_unless_asked(database):
    database.sites.append(
        MaigretSite(
            "DisabledDomain",
            {
                "url": "{username}.disabled.test",
                "protocol": "dns",
                "checkType": "status_code",
                "disabled": True,
            },
        )
    )

    sites = {}
    database.add_domain_check_sites(sites, "username")
    assert "DisabledDomain" not in sites
    assert len(dns_site_names(sites)) == 7

    sites = {}
    database.add_domain_check_sites(sites, "username", include_disabled=True)
    assert "DisabledDomain" in sites


@pytest.mark.parametrize(
    "argv",
    [
        ["alice"],
        ["--with-domains", "alice"],
        ["--with-domains", "--site", "GitHub", "alice"],
    ],
)
async def test_cli_selection_of_domains(argv):
    """`--with-domains` widens a default run, and only a default run."""
    captured = {}

    async def fake_search(**kwargs):
        captured["sites"] = kwargs["site_dict"]
        captured["check_domains"] = kwargs["check_domains"]
        return {}

    with patch.object(
        maigret_module.sys, 'argv', ['maigret', '--no-autoupdate', *argv]
    ), patch.object(maigret_module, 'maigret', fake_search):
        await maigret_module.main()

    sites = captured["sites"]
    if argv[0] == "--with-domains" and "--site" not in argv:
        assert captured["check_domains"] is True
        assert len(dns_site_names(sites)) == 7
    else:
        assert dns_site_names(sites) == []


async def test_ipv6_only_domain_is_claimed(resolver):
    """No A record is not absence: an IPv6-only host is registered."""
    resolver.query.side_effect = [
        aiodns.error.DNSError(aiodns.error.ARES_ENODATA, "no A record"),
        [SimpleNamespace(host="2001:db8::1")],
    ]

    results = await search()

    assert results["Domain"]["status"].status == MaigretCheckStatus.CLAIMED
    assert results["Domain"]["status"].error is None
    assert results["Domain"]["http_status"] == 200
    assert resolver.query.await_count == 2
    resolver.query.assert_awaited_with("synthetic.example.test", "AAAA")


async def test_name_without_a_and_without_aaaa_stays_available(resolver):
    resolver.query.side_effect = aiodns.error.DNSError(
        aiodns.error.ARES_ENODATA, "no address record"
    )

    results = await search(retries=2)

    status = results["Domain"]["status"]
    assert status.status == MaigretCheckStatus.AVAILABLE
    assert status.error is None
    assert results["Domain"]["http_status"] == 404
    assert checking.get_failed_sites(results) == []
    assert resolver.query.await_count == 2


async def test_aaaa_lookup_failure_is_unknown_not_available(resolver):
    """A broken AAAA query must not be read as a free domain."""
    resolver.query.side_effect = [
        aiodns.error.DNSError(aiodns.error.ARES_ENODATA, "no A record"),
        aiodns.error.DNSError(aiodns.error.ARES_ETIMEOUT, "synthetic timeout"),
    ]

    results = await search()

    status = results["Domain"]["status"]
    assert status.status == MaigretCheckStatus.UNKNOWN
    assert status.error.type == "DNS query failed"
    assert results["Domain"]["http_status"] == 0
    assert checking.get_failed_sites(results) == ["Domain"]


async def test_one_resolver_per_search_is_created_and_closed(monkeypatch):
    """A resolver per site leaked file descriptors for the whole run."""
    created = []
    closed = []

    def make_resolver(**kwargs):
        stub = SimpleNamespace(query=AsyncMock(), close=AsyncMock())
        stub.query.return_value = [SimpleNamespace(host="192.0.2.1")]
        stub.close.side_effect = lambda: closed.append(stub)
        created.append(stub)
        return stub

    monkeypatch.setattr(checking.aiodns, "DNSResolver", make_resolver)

    sites = {
        name: domain_site(name, f"{{username}}.{name.lower()}.test")
        for name in ("One", "Two", "Three")
    }
    for _ in range(2):
        await search(sites)

    assert len(created) == 2
    assert closed == created


async def test_checker_does_not_close_a_resolver_it_was_given(resolver):
    checker = checking.AiodnsDomainResolver(logger=Mock(), resolver=resolver)

    await checker.close()

    resolver.close.assert_not_called()


async def test_checker_closes_its_own_resolver(resolver):
    checker = checking.AiodnsDomainResolver(logger=Mock())

    await checker.close()

    resolver.close.assert_awaited_once_with()


def test_web_check_domains_setting_adds_the_dns_entries(tmp_path, monkeypatch):
    """The Settings modal's "Check Domains" checkbox had the same hole."""
    import asyncio
    import json

    from maigret.web import app as web_app_module

    db_file = tmp_path / "db.json"
    db_file.write_text(
        json.dumps(
            {
                "engines": {},
                "sites": {
                    "Ranked": {
                        "url": "https://example.test/{username}",
                        "checkType": "status_code",
                        "alexaRank": 1,
                        "tags": ["global"],
                    },
                    "DomainProbe": {
                        "url": "{username}.example.test",
                        "protocol": "dns",
                        "checkType": "status_code",
                        "alexaRank": 9223372036854775807,
                        "tags": ["global"],
                    },
                },
            }
        )
    )
    web_app_module.app.config["MAIGRET_DB_FILE"] = str(db_file)
    web_app_module.app.config["SETTINGS_FILE"] = str(tmp_path / "settings.json")

    captured = {}

    async def fake_search(**kwargs):
        captured.update(kwargs)
        return {}

    monkeypatch.setattr(web_app_module.maigret, "search", fake_search)

    with web_app_module.app.app_context():
        asyncio.run(
            web_app_module.maigret_search(
                "alice", {"top_sites": 1, "timeout": 1, "with_domains": True}
            )
        )

    assert sorted(captured["site_dict"]) == ["DomainProbe", "Ranked"]
    assert captured["check_domains"] is True
