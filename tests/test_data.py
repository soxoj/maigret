"""Maigret data test functions"""

import pytest
from maigret.result import MaigretCheckStatus
from maigret.utils import is_country_tag


TOP_SITES_ALEXA_RANK_LIMIT = 50

KNOWN_SOCIAL_DOMAINS = [
    "facebook.com",
    "instagram.com",
    "twitter.com",
    "tiktok.com",
    "vk.com",
    "reddit.com",
    "pinterest.com",
    "snapchat.com",
    "linkedin.com",
    "tumblr.com",
    "threads.net",
    "bsky.app",
    "myspace.com",
    "weibo.com",
    "mastodon.social",
    "gab.com",
    "minds.com",
    "clubhouse.com",
]


@pytest.mark.slow
def test_tags_validity(default_db):
    unknown_tags = set()

    tags = default_db._tags

    for site in default_db.sites:
        for tag in filter(lambda x: not is_country_tag(x), site.tags):
            if tag not in tags:
                unknown_tags.add(tag)

    # make sure all tags are known
    # if you see "unchecked" tag error, please, do
    # maigret --db `pwd`/maigret/resources/data.json --self-check --tag unchecked --use-disabled-sites
    assert unknown_tags == set()


@pytest.mark.slow
def test_top_sites_have_category_tag(default_db):
    """Top sites by alexaRank must have at least one category tag (not just country codes)."""
    sites_ranked = sorted(
        [s for s in default_db.sites if s.alexa_rank],
        key=lambda s: s.alexa_rank,
    )[:TOP_SITES_ALEXA_RANK_LIMIT]

    missing_category = []
    for site in sites_ranked:
        category_tags = [t for t in site.tags if not is_country_tag(t)]
        if not category_tags:
            missing_category.append(f"{site.name} (rank {site.alexa_rank})")

    assert missing_category == [], (
        f"{len(missing_category)} top-{TOP_SITES_ALEXA_RANK_LIMIT} sites have no category tag: "
        + ", ".join(missing_category[:20])
    )


@pytest.mark.slow
def test_no_unused_tags_in_registry(default_db):
    """Every tag in the registry should be used by at least one site."""
    all_used_tags = set()
    for site in default_db.sites:
        for tag in site.tags:
            if not is_country_tag(tag):
                all_used_tags.add(tag)

    registered_tags = set(default_db._tags)
    unused = registered_tags - all_used_tags

    assert unused == set(), f"Tags registered but not used by any site: {unused}"


@pytest.mark.slow
def test_social_networks_have_social_tag(default_db):
    """Known social network domains must have the 'social' tag."""
    from urllib.parse import urlparse

    missing_social = []
    for site in default_db.sites:
        url = site.url_main or ""
        try:
            hostname = urlparse(url).hostname or ""
        except Exception:
            continue
        for domain in KNOWN_SOCIAL_DOMAINS:
            if hostname == domain or hostname.endswith("." + domain):
                if "social" not in site.tags:
                    missing_social.append(f"{site.name} ({domain})")
                break

    assert missing_social == [], (
        f"{len(missing_social)} known social networks missing 'social' tag: "
        + ", ".join(missing_social)
    )


def test_planetaexcel_does_not_pin_bot_user_agent(default_db):
    """Planetaexcel is filtered by an Anubis bot rule that serves an HTTP 200
    'Access Denied' page to the python-requests User-Agent, which a
    status_code check reads as a found account for every username (#3191).
    The check must rely on Maigret's default browser User-Agent instead."""
    site = default_db.sites_dict["Planetaexcel"]
    assert not (site.headers or {}).get("User-Agent")


def test_cgtrader_disabled_behind_aws_waf(default_db):
    """CGTrader answers every profile URL, real or not, with an AWS WAF
    challenge (HTTP 202, empty body, x-amzn-waf-action: challenge), which a
    status_code check reads as a found account (#3163)."""
    site = default_db.sites_dict["CGTrader"]
    assert site.disabled is True
    assert "aws_waf_js_challenge" in site.protection


def test_wikiapiary_reload_page_is_an_error(default_db):
    """While its proxy reloads, the site answers every username with HTTP 200
    and the same waiting page (#3870)."""
    from unittest.mock import Mock
    from maigret.checking import process_site_result

    site = default_db.sites_dict["wikiapiary.com"]
    results_info = {
        "username": "adam",
        "parsing_enabled": False,
        "url_user": site.url.replace("{username}", "adam"),
    }
    body = "<html><head><title>Applying edge configuration</title></head></html>"
    result = process_site_result((body, 200, None), Mock(), Mock(), results_info, site)
    assert result["status"].status == MaigretCheckStatus.UNKNOWN


def test_dorisday_siteground_challenge_is_an_error(default_db):
    """The host answers a client it takes for a bot with HTTP 202 and a redirect
    to its captcha, which a status_code check reads as a found account (#3891)."""
    from unittest.mock import Mock
    from maigret.checking import process_site_result

    site = default_db.sites_dict["dorisday.net/forum"]
    results_info = {
        "username": "embuywtibw",
        "parsing_enabled": False,
        "url_user": site.url.replace("{username}", "embuywtibw"),
    }
    body = (
        '<html><head><link rel="icon" href="data:;"><meta http-equiv="refresh" '
        'content="0;/.well-known/sgcaptcha/?r=%2F&y=ipc:192.0.2.1:1766122198.027">'
        '</meta></head></html>'
    )
    result = process_site_result((body, 202, None), Mock(), Mock(), results_info, site)
    assert result["status"].status == MaigretCheckStatus.UNKNOWN


def _officiating_status(default_db, body, http_status, username):
    from unittest.mock import Mock
    from maigret.checking import process_site_result

    site = default_db.sites_dict["officiating"]
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(username=username),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_officiating_profile_url_follows_forum_migration(default_db):
    """The forum moved profiles from /members/<name>.html to /u/<name>; the old
    path now redirects for real accounts and answers a JSON 404 for the rest."""
    site = default_db.sites_dict["officiating"]
    assert site.url == "https://forum.officiating.com/u/{username}"


def test_officiating_missing_user_is_not_claimed(default_db):
    """A missing user gets an HTTP 404 JSON error with no HTML, so a body-marker
    check read it as a found account for every username (#3302)."""
    body = '{"errors":[{"status":"404","code":"not_found"}]}'
    assert (
        _officiating_status(default_db, body, 404, "zyiub6")
        == MaigretCheckStatus.AVAILABLE
    )


def test_officiating_existing_user_is_claimed(default_db):
    body = "<!doctype html><title>Rich - The Official Forum</title>"
    assert _officiating_status(default_db, body, 200, "rich") == MaigretCheckStatus.CLAIMED


def _bambu_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["Bambu Lab Forum"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": site.url_probe.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_bambu_missing_user_is_not_claimed(default_db):
    """A missing user answers the .json probe with a compact not_found JSON;
    the inherited status_code check read any soft 200 as a found account (#3363)."""
    body = '{"errors":["The requested URL or resource could not be found."],"error_type":"not_found"}'
    assert (
        _bambu_status(default_db, body, 200, "Ttd") == MaigretCheckStatus.AVAILABLE
    )


def test_bambu_missing_user_with_spaced_json_is_not_claimed(default_db):
    body = '{ "errors": [ "The requested URL or resource could not be found." ], "error_type": "not_found" }'
    assert (
        _bambu_status(default_db, body, 200, "Ttd") == MaigretCheckStatus.AVAILABLE
    )


def test_bambu_existing_user_is_claimed(default_db):
    body = '{"user_badges":[],"user":{"id":1,"username":"grandpa","avatar_template":"/user_avatar/forum.bambulab.com/grandpa/{size}/1_2.png"}}'
    assert _bambu_status(default_db, body, 200, "grandpa") == MaigretCheckStatus.CLAIMED


def test_bambu_hidden_profile_is_claimed(default_db):
    """A hidden profile's .json answer carries the basic user fields but no
    user_badges array at all, so the marker must not depend on it."""
    body = '{"user":{"id":170222,"username":"test","name":"Test","avatar_template":"/user_avatar/forum.bambulab.com/test/{size}/167737_2.png","profile_hidden":true}}'
    assert _bambu_status(default_db, body, 200, "test") == MaigretCheckStatus.CLAIMED


def test_bambu_unrecognized_body_is_not_claimed(default_db):
    """An unexpected soft 200 (a bot-wall page served to datacenter clients)
    carries no profile marker, so it must not read as a found account; the
    honest verdict for it stays out of scope of the substring check (#3363)."""
    body = "<html><body>checking your browser</body></html>"
    assert _bambu_status(default_db, body, 200, "Ttd") != MaigretCheckStatus.CLAIMED


def test_bambu_probe_url_is_json_endpoint(default_db):
    site = default_db.sites_dict["Bambu Lab Forum"]
    assert (
        site.url_probe.format(urlMain=site.url_main, username="grandpa")
        == "https://forum.bambulab.com/u/grandpa.json"
    )


def _filmweb_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["FilmWeb"]
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(username=username),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status




def _mau_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["mau"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": site.url_probe.format(**fields) if site.url_probe else site.url.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_mau_existing_user_is_claimed(default_db):
    """A real profile carries the registration-date table row in cp1251."""
    body = "Профайл пользователя rita Аватара О пользователе rita Любитель Зарегистрирован:&nbsp; 29.12.2002 Всего сообщений:&nbsp; 242"
    assert _mau_status(default_db, body, 200, "rita") == MaigretCheckStatus.CLAIMED


def test_mau_missing_user_is_not_claimed(default_db):
    """The forum answers a missing user with a soft-200 information page; the
    bot saw that page without the Cyrillic absence marker decoded (#3470)."""
    body = "Список форумов Информация &nbsp; Извините, такого пользователя не существует &nbsp; Copyright"
    assert (
        _mau_status(default_db, body, 200, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_mau_unrecognized_body_is_not_claimed(default_db):
    """An unexpected soft 200 (the bot-wall page the datacenter probe met)
    carries no profile marker, so it must not read as a found account."""
    body = "<html><body>CATS-форум :: Архив форума 2002-2009</body></html>"
    assert (
        _mau_status(default_db, body, 200, "NEMtETi71NAroRpE")
        != MaigretCheckStatus.CLAIMED
    )


def test_mau_claims_require_windows_1251_decoding(default_db):
    site = default_db.sites_dict["mau"]
    assert site.encoding == "windows-1251"


def _privetsochi_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["privetsochi.ru"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": site.url_probe.format(**fields) if site.url_probe else site.url.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_privetsochi_existing_user_is_claimed(default_db):
    """A real profile page is titled "Whois / Профиль <username>"."""
    body = "<html><head><title>Whois / Профиль anick</title></head><body>Личное</body></html>"
    assert _privetsochi_status(default_db, body, 200, "anick") == MaigretCheckStatus.CLAIMED


def test_privetsochi_missing_user_is_not_claimed(default_db):
    """A missing profile answers HTTP 404 with an error page that carries no
    profile marker (#3787)."""
    body = "<html><head><title>Ошибка / ПриветСочи.ру</title></head><body><h1>Ошибка: 404</h1><p>К сожалению, такой страницы не существует.</p></body></html>"
    assert (
        _privetsochi_status(default_db, body, 404, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_privetsochi_unrecognized_body_is_not_claimed(default_db):
    """A synthetic HTTP 200 response without the profile marker must not
    be reported as a found account (#3787)."""
    body = "<html><body>Access check</body></html>"
    assert (
        _privetsochi_status(default_db, body, 200, "nuneqsanubn")
        != MaigretCheckStatus.CLAIMED
    )


def _skeptikon_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["skeptikon.fr"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": site.url_probe.format(**fields) if site.url_probe else site.url.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_skeptikon_uses_the_peertube_engine_api_probe(default_db):
    """The HTML account URL serves the SPA shell, which datacenter probes can
    receive as a soft 200 for any username, so the entry rides the PeerTube
    engine and probes the accounts API instead (#3770)."""
    site = default_db.sites_dict["skeptikon.fr"]
    assert site.engine == "PeerTube"
    assert site.url == "{urlMain}/a/{username}"
    assert site.url_probe == "{urlMain}/api/v1/accounts/{username}"
    assert site.check_type == "status_code"


def test_skeptikon_existing_account_api_json_is_claimed(default_db):
    body = (
        '{"url":"https://skeptikon.fr/accounts/largumentarium",'
        '"name":"largumentarium","host":"skeptikon.fr"}'
    )
    assert (
        _skeptikon_status(default_db, body, 200, "largumentarium")
        == MaigretCheckStatus.CLAIMED
    )


def test_skeptikon_missing_account_api_404_is_available(default_db):
    """A missing account answers 404 on the accounts API with a JSON error
    body, which the status check reads as available (#3770)."""
    body = '{"type":"about:blank","title":"Not Found","detail":"Account not found","status":404}'
    assert (
        _skeptikon_status(default_db, body, 404, "fidvornprriwtk")
        == MaigretCheckStatus.AVAILABLE
    )


def test_filmweb_missing_user_is_not_claimed(default_db):
    """A missing profile answers HTTP 404 without the old body marker, so the
    message check reported every username as claimed (#3286)."""
    body = "<!doctype html><title>Nie znaleziono strony o podanym adresie.</title>"
    assert (
        _filmweb_status(default_db, body, 404, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_filmweb_existing_user_is_claimed(default_db):
    body = "<!doctype html><title>Adam - profil w Filmweb</title>"
    assert _filmweb_status(default_db, body, 200, "adam") == MaigretCheckStatus.CLAIMED


def test_filmweb_check_type_is_status_code(default_db):
    """The site no longer renders the JS redirect marker the absence check
    relied on, so the check must not depend on page body content."""
    site = default_db.sites_dict["FilmWeb"]
    assert site.check_type == "status_code"


def test_filmweb_main_url_is_site_root(default_db):
    """urlMain pointed at a user profile page instead of the site root."""
    site = default_db.sites_dict["FilmWeb"]
    assert site.url_main == "https://www.filmweb.pl"


def _weforum_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["Weforum"]
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(username=username),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_weforum_existing_profile_is_claimed(default_db):
    body = (
        '<script id="content-structured-data" type="application/ld+json">'
        '{"@context":"https://schema.org","@type":"Person","name":"Klaus Schwab"}'
        '</script>'
    )
    assert (
        _weforum_status(default_db, body, 200, "klaus-schwab")
        == MaigretCheckStatus.CLAIMED
    )


def test_weforum_missing_profile_is_not_claimed(default_db):
    """A synthetic HTTP 200 without the Person marker must not be claimed (#3364)."""
    body = "<!doctype html><title>Page not found | World Economic Forum</title>"
    assert (
        _weforum_status(default_db, body, 200, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_weforum_404_not_found_page_is_not_claimed(default_db):
    body = "<!doctype html><title>Page not found | World Economic Forum</title>"
    assert (
        _weforum_status(default_db, body, 404, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_weforum_akamai_403_is_unknown_not_available(default_db):
    body = (
        "<HTML><HEAD><TITLE>Access Denied</TITLE></HEAD>"
        "<BODY><H1>Access Denied</H1></BODY></HTML>"
    )
    assert (
        _weforum_status(default_db, body, 403, "noonewouldeverusethis7")
        == MaigretCheckStatus.UNKNOWN
    )


def test_weforum_check_type_is_message(default_db):
    site = default_db.sites_dict["Weforum"]
    assert site.check_type == "message"
    assert '"@type":"Person"' in site.presense_strs
    assert "tls_fingerprint" in site.protection


def test_weforum_organization_jsonld_is_not_claimed(default_db):
    """An Organization block in the same structured-data script must not read
    as a person profile: only the Person marker tells the pages apart."""
    body = (
        '<script id="content-structured-data" type="application/ld+json">'
        '{"@context":"https://schema.org","@type":"Organization","name":"World Economic Forum"}'
        '</script>'
    )
    assert (
        _weforum_status(default_db, body, 200, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_weforum_claimed_username_is_current(default_db):
    """The old adam-leismark profile now returns Page not found."""
    site = default_db.sites_dict["Weforum"]
    assert site.username_claimed == "klaus-schwab"


def test_engine_entries_do_not_override_check_type_blindly():
    """An entry on an engine must not swap the engine's check for another one
    without bringing its own markers.

    On forum engines the probe URL is a member search that answers 200 for
    anyone, so "status_code" on top of the engine's "message" claims every
    username. 318 entries got there through a saved constructor default
    (#3346, #3347). An entry that really needs another check type has to say
    how it tells the pages apart.
    """
    import json
    import os

    import maigret

    path = os.path.join(os.path.dirname(maigret.__file__), 'resources', 'data.json')
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    engines = data['engines']

    blind = sorted(
        name
        for name, site in data['sites'].items()
        if site.get('engine')
        and 'checkType' in site
        and site['checkType'] != engines[site['engine']]['site'].get('checkType')
        and not site.get('presenseStrs')
        and not site.get('absenceStrs')
    )
    assert not blind, (
        f"{len(blind)} engine entries override checkType without their own "
        f"markers: {', '.join(blind)}. Drop checkType so the engine's check "
        f"applies, or add presenseStrs/absenceStrs that tell the pages apart."
    )


def test_wow_circle_disabled_behind_login_wall(default_db):
    """WOW Circle serves guests the same not-authorized page for the configured
    claimed and unclaimed controls, without the vBulletin absence markers, so
    every probe reads as claimed (#3460)."""
    site = default_db.sites_dict["WOW Circle"]
    assert site.disabled is True
    assert "login" in site.protection
    mirror = default_db.sites_dict["forum.wowcircle.com"]
    assert mirror.disabled is True
    assert "login" in mirror.protection


def test_interfaith_disabled_behind_xenforo_bot_guard(default_db):
    """Interfaith answers every member-search URL, real or not, with the
    XenForo bot-guard challenge page (HTTP 200, no member markers), which a
    message check without presence markers reads as a found account (#3498)."""
    site = default_db.sites_dict["Interfaith"]
    assert site.disabled is True
    assert "custom_bot_protection" in site.protection


def test_compcar_disabled_member_pages_gone(default_db):
    """compcar.ru's member search answers nginx 410 Gone for the recorded
    claimed username and the bot-probed random usernames, so the vBulletin
    message check reads an error page instead of a profile (#3711); no
    working alternative username endpoint could be confirmed, so the check
    is disabled."""
    site = default_db.sites_dict["compcar.ru"]
    assert site.disabled is True


def test_compcar_excluded_from_search_but_diagnosable(default_db):
    """A disabled site leaves the default search selection (the CLI passes
    use_disabled_sites=False) and stays reachable for diagnosis through
    --use-disabled-sites."""
    assert "compcar.ru" not in default_db.ranked_sites_dict(disabled=False)
    assert "compcar.ru" in default_db.ranked_sites_dict(disabled=True)


def test_spatial_disabled_profile_urls_serve_marketing_page(default_db):
    """Spatial answers every profile URL, the recorded controls or a random
    name, with the marketing home page shell (HTTP 200, no profile data, no
    username lookup request in the browser), so the status code check reads
    any name as claimed (#3731)."""
    site = default_db.sites_dict["Spatial"]
    assert site.disabled is True


def test_spatial_excluded_from_search_but_diagnosable(default_db):
    """A disabled site leaves the default search selection (the CLI passes
    use_disabled_sites=False) and stays reachable for diagnosis through
    --use-disabled-sites."""
    assert "Spatial" not in default_db.ranked_sites_dict(disabled=False)
    assert "Spatial" in default_db.ranked_sites_dict(disabled=True)


def _dota2_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["Dota2"]
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(username=username),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def _livelib_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["LiveLib"]
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(username=username),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_livelib_profile_page_is_claimed(default_db):
    """A reader profile renders the ForeignProfile component, so the message
    check reads it as claimed."""
    body = 'W7189G_ProfilePage\"],[\"$\",\"$L2e\",null,{\"userId\":12970}]}]],[\"ForeignProfile\"]'
    assert _livelib_status(default_db, body, 200, "blue") == MaigretCheckStatus.CLAIMED


def test_livelib_missing_user_is_available(default_db):
    """A missing profile answers HTTP 404 with the site's not-found page and
    no profile marker."""
    body = '\"notFound\":[[\"$\",\"h1\",null,{\"children\":\"Страница не найдена\"}]]'
    assert (
        _livelib_status(default_db, body, 404, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_livelib_unrecognized_200_page_is_not_claimed(default_db):
    """The bot probe met an unrecognized soft 200 page; without the profile
    marker it must not read as a found account (#3376)."""
    body = "<html><body>DDoS-Guard like wall</body></html>"
    assert _livelib_status(default_db, body, 200, ".ZcNmTUlYDBD.9d") != MaigretCheckStatus.CLAIMED


def test_livelib_403_wall_is_unknown(default_db):
    """Dot-containing usernames hit an nginx 403 wall; a refused request is
    an error, not evidence the username is free."""
    body = "<html><head><title>403 Forbidden</title></head><body></body></html>"
    assert (
        _livelib_status(default_db, body, 403, ".C-J6QL2sbpy")
        == MaigretCheckStatus.UNKNOWN
    )


def test_livelib_configuration(default_db):
    """The check is marker-based and runs through the curl_cffi Chrome client;
    the empty User-Agent header that triggered the DDoS-Guard wall is gone."""
    site = default_db.sites_dict["LiveLib"]
    assert not site.disabled
    assert site.check_type == "message"
    assert site.presense_strs == ["ForeignProfile"]
    assert "tls_fingerprint" in site.protection
    assert "User-Agent" not in (site.headers or {})


def _masto_es_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["masto.es"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": site.url_probe.format(**fields) if site.url_probe else site.url.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_masto_es_existing_account_is_claimed(default_db):
    """The accounts lookup API answers an existing account with JSON that
    starts with the account id."""
    body = '{"id":"1","username":"juanky","acct":"juanky","display_name":"Juanky"}'
    assert _masto_es_status(default_db, body, 200, "juanky") == MaigretCheckStatus.CLAIMED


def test_masto_es_missing_account_is_available(default_db):
    """A missing account answers 404 with the JSON error body."""
    body = '{"error":"Record not found"}'
    assert (
        _masto_es_status(default_db, body, 404, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_masto_es_status_page_is_unknown(default_db):
    """While the instance is degraded every path answers HTTP 200 with the
    outage status page; a recognized maintenance page is an error condition,
    not evidence about the username (#3683)."""
    body = (
        '<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">'
        '<link rel="icon" href="/icon.svg">'
        '<link rel="manifest" href="/api/status-page/mastoes/manifest.json">'
        "<title>masto.es</title></head><body>"
        '<div class="noscript-message">masto.es</div></body></html>'
    )
    assert (
        _masto_es_status(default_db, body, 200, "dgurbjilvhev")
        == MaigretCheckStatus.UNKNOWN
    )


def test_masto_es_claimed_account_mentioning_not_found_text_is_claimed(default_db):
    """The former absence marker searched the whole body, so a real account
    whose display name mentions the error text would read as available."""
    body = '{"id":"1","username":"juanky","display_name":"Record not found collector"}'
    assert _masto_es_status(default_db, body, 200, "juanky") == MaigretCheckStatus.CLAIMED


def test_masto_es_configuration(default_db):
    """The Mastodon engine defaults to checkType status_code, which claims
    every username while the instance serves its soft-200 status page."""
    site = default_db.sites_dict["masto.es"]
    assert not site.disabled
    assert site.check_type == "message"
    assert site.presense_strs == ['"id":']
    assert not site.absence_strs
    assert site.errors_dict == {
        "/api/status-page/": "Instance status page (maintenance)"
    }
    assert site.url_probe == "{urlMain}/api/v1/accounts/lookup?acct={username}"


def test_dota2_requires_results_list_marker(default_db):
    site = default_db.sites_dict["Dota2"]
    assert site.check_type == "message"
    assert '<ul class="forum-section__list' in site.presense_strs


def test_dota2_existing_user_is_claimed(default_db):
    body = (
        '<ul class="forum-section__list mt20">'
        '<li class="forum-section__item">'
        '<a href="/forum/members/farts.738611/">farts</a></li></ul>'
    )
    assert _dota2_status(default_db, body, 200, "farts") == MaigretCheckStatus.CLAIMED


def test_dota2_missing_user_is_available(default_db):
    body = (
        '<div id="no-activity-posts" class="mt32 text-centered">'
        "Результаты отсутствуют</div>"
    )
    assert (
        _dota2_status(default_db, body, 200, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_dota2_unexpected_200_page_is_not_claimed(default_db):
    """Datacenter HTTP 200 responses lacking both the search results list and
    the Russian absence text must not be treated as claimed (#3477)."""
    body = "<html><head><title>dota2.ru</title></head><body>Please wait...</body></html>"
    assert (
        _dota2_status(default_db, body, 200, "qtXQfA-uQ7RDI.Wt7")
        == MaigretCheckStatus.AVAILABLE
    )


def _phpbb_search_status(default_db, body):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["forum.alconar.ru"]
    url = site.url.format(urlMain=site.url_main, urlSubpath=site.url_subpath, username="alex")
    info = {"username": "alex", "parsing_enabled": False, "url_user": url, "url_probe": url}
    return process_site_result((body, 200, None), Mock(), Mock(), info, site)["status"].status


def test_phpbb_search_flood_page_is_unknown(default_db):
    assert default_db.sites_dict["forum.alconar.ru"].engine == "phpBB/Search"
    for text in (
        "Sorry but you cannot use search at this time. Please try again in 12 seconds.",
        "Вы не можете произвести поиск сразу после предыдущего. Попробуйте через 20 секунд.",
    ):
        body = f'<div class="inner"><h2>Information</h2><p>{text}</p></div>'
        assert _phpbb_search_status(default_db, body) == MaigretCheckStatus.UNKNOWN


def test_phpbb_search_results_still_claimed(default_db):
    body = '<div class="postprofile"><a class="username-coloured">alex</a></div>'
    assert _phpbb_search_status(default_db, body) == MaigretCheckStatus.CLAIMED


def test_tiktok_absence_strings_cover_not_found_status(default_db):
    site = default_db.sites_dict["TikTok"]

    assert '"statusCode":10221' in site.absence_strs


def _vsemayki_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["Vsemayki"]
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(username=username),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_vsemayki_requires_canonical_designer_marker(default_db):
    site = default_db.sites_dict["Vsemayki"]
    assert site.check_type == "message"
    assert (
        '<link rel="canonical" href="https://www.vsemayki.ru/designer/{username}"'
        in site.presense_strs
    )


def test_vsemayki_designer_profile_is_claimed(default_db):
    body = (
        '<head><link rel="canonical" href="https://www.vsemayki.ru/designer/alex"/>'
        "<title>ALEX - мерч, подарки, вещи с принтом купить в интернет-магазине Vsemayki</title></head>"
    )
    assert _vsemayki_status(default_db, body, 200, "alex") == MaigretCheckStatus.CLAIMED


def test_vsemayki_missing_designer_is_available(default_db):
    body = (
        '<head><meta property="og:title" content="404 Not Found"/>'
        "<title>Запрашиваемая Вами страница не найдена.</title></head>"
    )
    assert (
        _vsemayki_status(default_db, body, 404, "noonewouldeverusethis77777")
        == MaigretCheckStatus.AVAILABLE
    )


def test_vsemayki_unrecognized_200_page_is_not_claimed(default_db):
    """Soft 200 responses lacking the designer canonical link must not read as
    found accounts (#3266)."""
    body = "<!DOCTYPE html><html lang='ru'><head><title>Vsemayki</title></head><body></body></html>"
    assert _vsemayki_status(default_db, body, 200, "zq8xk2vb91") == MaigretCheckStatus.AVAILABLE


def _aryion_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["Aryion"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": (site.url_probe or site.url).format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_aryion_existing_user_is_claimed(default_db):
    """A real profile page carries the user's gallery title (#3732)."""
    body = "<html><head><title>g4 :: ShaboJohnson&#039;s Gallery, Art &amp; Profile</title></head></html>"
    assert _aryion_status(default_db, body, 200, "ShaboJohnson") == MaigretCheckStatus.CLAIMED


def test_aryion_profile_marker_is_case_insensitive(default_db):
    """The site answers the canonical spelling whatever case was searched."""
    body = "<html><head><title>g4 :: ShaboJohnson&#039;s Gallery, Art &amp; Profile</title></head></html>"
    assert _aryion_status(default_db, body, 200, "shabojohnson") == MaigretCheckStatus.CLAIMED


def test_aryion_missing_user_404_page_is_available(default_db):
    body = "<html><head><title>g4 :: Error 404 NOT FOUND</title></head></html>"
    assert (
        _aryion_status(default_db, body, 404, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_aryion_datacenter_soft_200_is_not_claimed(default_db):
    """The bot probe saw a soft 200 for random missing users; a page without
    the profile title must not read as a found account (#3732)."""
    body = "<html><body>Access denied. Please verify you are a human.</body></html>"
    assert _aryion_status(default_db, body, 200, "otetddpniin") != MaigretCheckStatus.CLAIMED


def _dumskaya_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["dumskaya.net"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": site.url_probe.format(**fields) if site.url_probe else site.url.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_dumskaya_existing_user_is_claimed(default_db):
    """A real profile page is titled with the requested username (#3794)."""
    body = "<html><head><title>Пользователь Думская.net: test</title></head><body>Дата регистрации 2011-05-08 13:58:20</body></html>"
    assert _dumskaya_status(default_db, body, 200, "test") == MaigretCheckStatus.CLAIMED


def test_dumskaya_missing_user_placeholder_is_available(default_db):
    """An unknown username renders the placeholder profile keyed to asdffdsa
    instead of the requested name (#3794)."""
    body = "<html><head><title>Пользователь Думская.net: asdffdsa</title></head><body><h1>asdffdsa</h1>Комментарии которые оставил asdffdsa:</body></html>"
    assert (
        _dumskaya_status(default_db, body, 200, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_dumskaya_unrecognized_body_is_not_claimed(default_db):
    """A page without the title marker must not read as a found account."""
    body = "<html><head><title>Думская.net</title></head><body>Access denied</body></html>"
    assert (
        _dumskaya_status(default_db, body, 200, "nuneqsanubn")
        != MaigretCheckStatus.CLAIMED
    )


def test_dumskaya_configuration(default_db):
    """The re-enabled entry anchors on the placeholder identity and decodes
    the cp1251 profile pages (#3794)."""
    site = default_db.sites_dict["dumskaya.net"]
    assert not site.disabled
    assert site.encoding == "windows-1251"
    assert site.absence_strs == ["<title>Пользователь Думская.net: asdffdsa</title>"]
    assert site.presense_strs == ["<title>Пользователь Думская.net: {username}</title>"]
def test_dumskaya_literal_placeholder_name_is_available(default_db):
    """The fallback identity itself renders the placeholder page (#3794)."""
    body = "<html><head><title>Пользователь Думская.net: asdffdsa</title></head><body><h1>asdffdsa</h1></body></html>"
    assert _dumskaya_status(default_db, body, 200, "asdffdsa") == MaigretCheckStatus.AVAILABLE


def test_dumskaya_profile_mentioning_placeholder_name_is_claimed(default_db):
    """A real profile whose page mentions the fallback identity outside the
    title is still claimed (#3794)."""
    body = "<html><head><title>Пользователь Думская.net: test</title></head><body>Комментарии которые оставил asdffdsa:</body></html>"
    assert _dumskaya_status(default_db, body, 200, "test") == MaigretCheckStatus.CLAIMED


def test_dumskaya_title_of_longer_name_is_not_claimed(default_db):
    """Requesting a shorter name must not match the title of a longer one."""
    body = "<html><head><title>Пользователь Думская.net: test123</title></head></html>"
    assert _dumskaya_status(default_db, body, 200, "test") != MaigretCheckStatus.CLAIMED


def _kharkovforum_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["KharkovForum"]
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(
            urlMain=site.url_main, urlSubpath=site.url_subpath, username=username
        ),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_kharkovforum_configuration(default_db):
    """The re-enabled entry probes the XenForo member search and anchors on
    the login wall instead of the vBulletin member page (#3794)."""
    site = default_db.sites_dict["KharkovForum"]
    assert not site.disabled
    assert site.engine == "XenForo"
    assert site.check_type == "message"
    assert site.ignore403
    assert site.url_main == "https://www.kharkovforum.com"
    assert "Забули пароль" in site.presense_strs
    assert "Видатні користувачі" in site.absence_strs
    assert (
        site.url.format(
            urlMain=site.url_main, urlSubpath=site.url_subpath, username="blue"
        )
        == "https://www.kharkovforum.com/members/?username=blue"
    )


def test_kharkovforum_existing_user_is_claimed(default_db):
    """An existing username redirects the member search to the login-walled
    profile page (#3794)."""
    body = (
        "<html><head><title>Увійти</title></head><body>"
        "Увійти Реєстрація "
        '<a href="/login/lost-password">Забули пароль?</a>'
        "</body></html>"
    )
    assert _kharkovforum_status(default_db, body, 403, "blue") == MaigretCheckStatus.CLAIMED


def test_kharkovforum_missing_user_is_available(default_db):
    """An unknown username stays on the notable members list (#3794)."""
    body = (
        "<html><head><title>Видатні користувачі</title></head><body>"
        "Видатні користувачі Зареєстровані користувачі Увійти Реєстрація"
        "</body></html>"
    )
    assert (
        _kharkovforum_status(default_db, body, 200, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_kharkovforum_unexpected_page_is_not_claimed(default_db):
    """A page without either marker must not read as a found account."""
    body = "<html><head><title>Харьков Форум</title></head><body>Головна</body></html>"
    assert (
        _kharkovforum_status(default_db, body, 200, "qZXbT-uQ7RDl")
        != MaigretCheckStatus.CLAIMED
    )


def test_kharkovforum_absence_wins_over_presence(default_db):
    """A page carrying both markers reads as not found: the absence marker
    decides, so a login link inside a results page cannot flip the outcome."""
    body = (
        "<html><head><title>Видатні користувачі</title></head><body>"
        "Видатні користувачі "
        '<a href="/login/lost-password">Забули пароль?</a>'
        "</body></html>"
    )
    assert (
        _kharkovforum_status(default_db, body, 200, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def _rpgrussia_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["RPGRussia"]
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(
            urlMain=site.url_main, urlSubpath=site.url_subpath, username=username
        ),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_rpgrussia_configuration(default_db):
    """The re-enabled entry probes the XenForo member search and anchors on
    the Russian login wall instead of the notable members list (#3794)."""
    site = default_db.sites_dict["RPGRussia"]
    assert not site.disabled
    assert site.engine == "XenForo"
    assert site.check_type == "message"
    assert site.ignore403
    assert site.url_main == "https://rpgrussia.com"
    assert "Забыли пароль" in site.presense_strs
    assert "Выдающиеся пользователи" in site.absence_strs
    assert (
        site.url.format(
            urlMain=site.url_main, urlSubpath=site.url_subpath, username="adam"
        )
        == "https://rpgrussia.com/members/?username=adam"
    )


def test_rpgrussia_existing_user_is_claimed(default_db):
    """An existing username redirects the member search to the login-walled
    profile page (#3794)."""
    body = (
        "<html><head><title>Войти | RPG Russia</title></head><body>"
        "Войти Регистрация "
        '<a href="/login/lost-password">Забыли пароль?</a>'
        "</body></html>"
    )
    assert _rpgrussia_status(default_db, body, 403, "adam") == MaigretCheckStatus.CLAIMED


def test_rpgrussia_missing_user_is_available(default_db):
    """An unknown username stays on the notable members list (#3794)."""
    body = (
        "<html><head><title>Выдающиеся пользователи | RPG Russia</title></head><body>"
        "Выдающиеся пользователи Зарегистрированные пользователи Войти Регистрация"
        "</body></html>"
    )
    assert (
        _rpgrussia_status(default_db, body, 200, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_rpgrussia_unexpected_page_is_not_claimed(default_db):
    """A page without either marker must not read as a found account."""
    body = "<html><head><title>RPG Russia</title></head><body>Форум</body></html>"
    assert (
        _rpgrussia_status(default_db, body, 200, "qZXbT-uQ7RDl")
        != MaigretCheckStatus.CLAIMED
    )


def test_rpgrussia_absence_wins_over_presence(default_db):
    """A page carrying both markers reads as not found: the absence marker
    decides, so a login link inside a results page cannot flip the outcome."""
    body = (
        "<html><head><title>Выдающиеся пользователи | RPG Russia</title></head><body>"
        "Выдающиеся пользователи "
        '<a href="/login/lost-password">Забыли пароль?</a>'
        "</body></html>"
    )
    assert (
        _rpgrussia_status(default_db, body, 200, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def _pedsovet_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["Pedsovet"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": site.url_probe.format(**fields) if site.url_probe else site.url.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_pedsovet_existing_user_is_claimed(default_db):
    """A real profile is titled as the member's personal page (#3794)."""
    body = (
        "<html><head><title>Ирина Шеина - личная страница на Pedsovet.su</title></head>"
        "<body>Логин: blue</body></html>"
    )
    assert _pedsovet_status(default_db, body, 200, "blue") == MaigretCheckStatus.CLAIMED


def test_pedsovet_missing_user_is_available(default_db):
    """An unknown name gets a bare not-found reply."""
    body = "Пользователь не найден"
    assert (
        _pedsovet_status(default_db, body, 200, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_pedsovet_other_page_is_not_claimed(default_db):
    """A page without the personal-page title must not read as a found account."""
    body = "<html><head><title>Pedsovet.su</title></head><body>Access denied</body></html>"
    assert _pedsovet_status(default_db, body, 200, "d8f0a9c3b1e2") != MaigretCheckStatus.CLAIMED


def test_pedsovet_configuration(default_db):
    """The re-enabled entry adds the personal-page title marker on top of the
    uCoz engine markers (#3794)."""
    site = default_db.sites_dict["Pedsovet"]
    assert not site.disabled
    assert " - личная страница на Pedsovet.su</title>" in site.presense_strs
    assert "Пользователь не найден" in site.absence_strs


def _radiokot_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["Radiokot"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": site.url_probe.format(**fields) if site.url_probe else site.url.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_radiokot_author_with_posts_is_claimed(default_db):
    """An author search that lists posts shows phpBB post profiles (#3794)."""
    body = '<html><body><div class="postprofile">adam</div></body></html>'
    assert _radiokot_status(default_db, body, 200, "adam") == MaigretCheckStatus.CLAIMED


def test_radiokot_unknown_author_is_available(default_db):
    """An unknown author gets phpBB's no-results line."""
    body = "<html><body>Подходящих тем или сообщений не найдено.</body></html>"
    assert (
        _radiokot_status(default_db, body, 200, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_radiokot_flood_control_is_not_claimed(default_db):
    """The search flood-control page must read as an error, not as a found
    account (#3794)."""
    body = (
        "<html><head><title>Форум РадиоКот - Информация</title></head><body>"
        "Вы не можете произвести поиск сразу после предыдущего. "
        "Попробуйте через 4 секунды.</body></html>"
    )
    status = _radiokot_status(default_db, body, 200, "d8f0a9c3b1e2")
    assert status == MaigretCheckStatus.UNKNOWN


def test_radiokot_configuration(default_db):
    site = default_db.sites_dict["Radiokot"]
    assert not site.disabled
    assert site.presense_strs == ["postprofile"]
    assert "Вы не можете произвести поиск сразу после предыдущего" in site.errors


def _opennet_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["OpenNet"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": site.url_probe.format(**fields) if site.url_probe else site.url.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_opennet_existing_user_is_claimed(default_db):
    """A real profile lists the user's publications and messages (#3794)."""
    body = (
        "<html><head><title>OpenNET: Профиль пользователя</title></head><body>"
        "<tr><td>Публикации </td></tr>"
        "<tr><td class=\"tnews\"><center>Публикации отсутствуют</center></td></tr>"
        "<tr><td>Сообщения (6)</td></tr></body></html>"
    )
    assert _opennet_status(default_db, body, 200, "anonismus") == MaigretCheckStatus.CLAIMED


def test_opennet_missing_user_is_available(default_db):
    """An unknown name renders the same profile template with a not-found line."""
    body = (
        "<html><head><title>OpenNET: Профиль пользователя</title></head><body>"
        "Имя участника не найдено</body></html>"
    )
    assert (
        _opennet_status(default_db, body, 200, "noneownsthisusername")
        == MaigretCheckStatus.AVAILABLE
    )


def test_opennet_cookie_stub_is_not_claimed(default_db):
    """Without the btime cookie the site serves a reload stub to every name;
    it must not read as a found account (#3794)."""
    body = (
        "<li>Loading....<script>setTimeout(() => {document.cookie='btime=1.1; path=/';"
        "window.location.reload();}, 2000);</script>"
    )
    assert _opennet_status(default_db, body, 200, "d8f0a9c3b1e2") != MaigretCheckStatus.CLAIMED


def test_opennet_configuration(default_db):
    """The re-enabled entry sends the btime cookie that skips the reload stub
    and anchors on the publications section of a real profile (#3794)."""
    site = default_db.sites_dict["OpenNet"]
    assert not site.disabled
    assert site.headers == {"Cookie": "btime=1.1"}
    assert site.presense_strs == ["<tr><td>Публикации </td></tr>"]
    assert site.absence_strs == ["Имя участника не найдено"]

def _vc_ru_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["VC.ru"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": site.url_probe.format(**fields) if site.url_probe else site.url.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_vc_ru_existing_blog_is_claimed(default_db):
    """A personal blog page is titled "... @id — блог на vc.ru" (#3794)."""
    body = (
        "<html><head><title>Александр Горный @id744127 — блог на vc.ru</title>"
        '<meta property="og:title" content="Александр Горный @id744127 — блог на vc.ru">'
        "</head><body><h1>Александр Горный</h1></body></html>"
    )
    assert _vc_ru_status(default_db, body, 200, "id744127") == MaigretCheckStatus.CLAIMED


def test_vc_ru_deleted_account_is_not_claimed(default_db):
    """A deleted account keeps the blog title but its heading reads
    "Аккаунт удален", so it must not count as a found account (#3794)."""
    body = (
        "<html><head><title>Аккаунт удален @id1 — блог на vc.ru</title></head>"
        '<body><div class="subsite-card__name"><h1>Аккаунт удален</h1></div>'
        "</body></html>"
    )
    assert _vc_ru_status(default_db, body, 200, "id1") != MaigretCheckStatus.CLAIMED


def test_vc_ru_community_is_not_claimed(default_db):
    """Community pages share the /{username} path and answer 200, but they are
    titled "... (@name) — Сообщество на vc.ru" (#3794)."""
    body = (
        "<html><head><title>Дизайн (@design) — Сообщество на vc.ru</title></head>"
        "<body></body></html>"
    )
    assert _vc_ru_status(default_db, body, 200, "design") != MaigretCheckStatus.CLAIMED


def test_vc_ru_unknown_name_is_available(default_db):
    """An unknown name gets the 404 page, which has no blog marker."""
    body = "<html><head></head><body>Страница не найдена</body></html>"
    assert (
        _vc_ru_status(default_db, body, 404, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_vc_ru_configuration(default_db):
    site = default_db.sites_dict["VC.ru"]
    assert not site.disabled
    assert site.url == "https://vc.ru/{username}"
    assert site.presense_strs == ["— блог на vc.ru"]
    assert site.absence_strs == ["<h1>Аккаунт удален</h1>"]

def _dtf_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["DTF"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": site.url_probe.format(**fields) if site.url_probe else site.url.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_dtf_existing_blog_is_claimed(default_db):
    """A personal blog page is titled "... @id — блог на DTF" (#3794)."""
    body = (
        "<html><head><title>Luk @id744127 — блог на DTF</title>"
        '<meta property="og:title" content="Luk @id744127 — блог на DTF">'
        "</head><body><h1>Luk</h1></body></html>"
    )
    assert _dtf_status(default_db, body, 200, "id744127") == MaigretCheckStatus.CLAIMED


def test_dtf_deleted_account_is_not_claimed(default_db):
    """Same platform as VC.ru: a deleted account keeps the blog title but its
    heading reads "Аккаунт удален", so it must not count as found (#3794)."""
    body = (
        "<html><head><title>Аккаунт удален @id1 — блог на DTF</title></head>"
        '<body><div class="subsite-card__name"><h1>Аккаунт удален</h1></div>'
        "</body></html>"
    )
    assert _dtf_status(default_db, body, 200, "id1") != MaigretCheckStatus.CLAIMED


def test_dtf_community_is_not_claimed(default_db):
    """Community pages share the /{username} path and answer 200, but they are
    titled "... (@name) — Сообщество на DTF" (#3794)."""
    body = (
        "<html><head><title>Офтоп (@flood) — Сообщество на DTF</title></head>"
        "<body></body></html>"
    )
    assert _dtf_status(default_db, body, 200, "flood") != MaigretCheckStatus.CLAIMED


def test_dtf_unknown_name_is_available(default_db):
    """An unknown name gets the 404 page, which has no blog marker."""
    body = "<html><head></head><body>Страница не найдена</body></html>"
    assert (
        _dtf_status(default_db, body, 404, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_dtf_configuration(default_db):
    site = default_db.sites_dict["DTF"]
    assert not site.disabled
    assert site.url == "https://dtf.ru/{username}"
    assert site.presense_strs == ["— блог на DTF"]
    assert site.absence_strs == ["<h1>Аккаунт удален</h1>"]


def _medikforum_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["Medikforum"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": (
            site.url_probe.format(**fields)
            if site.url_probe
            else site.url.format(**fields)
        ),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_medikforum_existing_user_is_claimed(default_db):
    """A real profile page heads its details with "Пользователь: <name>" (#3794)."""
    body = (
        "<html><head><title>HoRRoR MedikForum.ru</title></head><body>"
        '<td align="left" class="ntitle">Пользователь: HoRRoR</td>'
        "</body></html>"
    )
    assert (
        _medikforum_status(default_db, body, 200, "HoRRoR")
        == MaigretCheckStatus.CLAIMED
    )


def test_medikforum_unknown_name_is_available(default_db):
    """An unknown name gets a 404 page that says the user was not found."""
    body = (
        "<html><head><title>adam MedikForum.ru</title></head><body>"
        '<div class="error">Пользователь с таким именем не найден.</div>'
        "</body></html>"
    )
    assert (
        _medikforum_status(default_db, body, 404, "adam")
        == MaigretCheckStatus.AVAILABLE
    )


def test_medikforum_old_search_404_is_not_claimed(default_db):
    """The retired forum author search answered 404 for every name; a page
    without the profile heading must not read as a found account (#3794)."""
    body = (
        "<html><head><title>404 Not Found</title></head><body>"
        "<h1>Not Found</h1><p>The requested URL was not found on this server.</p>"
        "</body></html>"
    )
    assert (
        _medikforum_status(default_db, body, 404, "d8f0a9c3b1e2")
        != MaigretCheckStatus.CLAIMED
    )


def test_medikforum_configuration(default_db):
    site = default_db.sites_dict["Medikforum"]
    assert not site.disabled
    assert site.url == "https://www.medikforum.ru/user/{username}/"
    assert site.presense_strs == ['class="ntitle">Пользователь: ']
    assert site.absence_strs == ["Пользователь с таким именем не найден."]


def _pogovorim_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["Pogovorim"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": (
            site.url_probe.format(**fields)
            if site.url_probe
            else site.url.format(**fields)
        ),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_pogovorim_existing_user_is_claimed(default_db):
    """A real profile page heads its details with "Профиль пользователя <name>"
    (#3794)."""
    body = (
        "<html><head><title>Ver &raquo; Советы и лайфхаки</title></head><body>"
        '<div class="news-header">Профиль пользователя Ver</div>'
        '<ul class="userinfo"></ul></body></html>'
    )
    assert _pogovorim_status(default_db, body, 200, "Ver") == MaigretCheckStatus.CLAIMED


def test_pogovorim_unknown_name_is_available(default_db):
    """An unknown name gets a 200 page that says the user was not found."""
    body = (
        "<html><head><title>zq7x9k2m4p1 &raquo; Советы и лайфхаки</title></head><body>"
        '<div class="news-text">Пользователь с таким именем не найден.</div>'
        "</body></html>"
    )
    assert (
        _pogovorim_status(default_db, body, 200, "zq7x9k2m4p1")
        == MaigretCheckStatus.AVAILABLE
    )


def test_pogovorim_page_without_profile_header_is_not_claimed(default_db):
    """The profile URL answers 200 for every name and the title repeats the
    requested name, so a page without the profile heading must not read as a
    found account (#3794)."""
    body = (
        "<html><head><title>d8f0a9c3b1e2 &raquo; Советы и лайфхаки</title></head>"
        '<body><div class="news-text">Загрузка...</div></body></html>'
    )
    assert (
        _pogovorim_status(default_db, body, 200, "d8f0a9c3b1e2")
        != MaigretCheckStatus.CLAIMED
    )


def test_pogovorim_configuration(default_db):
    site = default_db.sites_dict["Pogovorim"]
    assert not site.disabled
    assert site.url == "https://pogovorim.by/user/{username}/"
    assert site.presense_strs == ['<div class="news-header">Профиль пользователя ']
    assert site.absence_strs == ["Пользователь с таким именем не найден."]


def _velog_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["Velog"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": (
            site.url_probe.format(**fields)
            if site.url_probe
            else site.url.format(**fields)
        ),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_velog_existing_user_is_claimed(default_db):
    """The GraphQL API returns the user object for a real account (#3826)."""
    body = (
        '{"data":{"user":{"id":"c7507240-093b-11ea-9aae-a58a86bb0520",'
        '"username":"qlgks1"}}}'
    )
    assert _velog_status(default_db, body, 200, "qlgks1") == MaigretCheckStatus.CLAIMED


def test_velog_unknown_name_is_available(default_db):
    """The GraphQL API answers 200 with "user":null for an unknown name, while
    the profile page itself answers 200 for every name (#3826)."""
    body = '{"data":{"user":null}}'
    assert (
        _velog_status(default_db, body, 200, "yygzexulopkkuk")
        == MaigretCheckStatus.AVAILABLE
    )


def test_velog_response_without_user_object_is_not_claimed(default_db):
    """A 200 response that carries neither the user object nor the null marker
    must not read as a found account (#3826)."""
    body = '{"errors":[{"message":"Unexpected error"}]}'
    assert (
        _velog_status(default_db, body, 200, "rafucjgebbxz")
        != MaigretCheckStatus.CLAIMED
    )


def test_velog_configuration(default_db):
    site = default_db.sites_dict["Velog"]
    assert not site.disabled
    assert site.url == "https://velog.io/@{username}/posts"
    assert site.url_probe == "https://v2.velog.io/graphql"
    assert site.request_method == "POST"
    assert site.check_type == "message"
    assert site.presense_strs == ['"user":{"id":']
    assert site.absence_strs == ['"user":null']


def _hipforums_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["Hipforums"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
        "url_probe": site.url_probe.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_hipforums_existing_user_is_claimed(default_db):
    """Member profiles are behind a login wall for guests, but the member
    autocomplete answers them with JSON (#3794)."""
    body = (
        '{"results":{"drumminmama":{"avatar":"data\\/avatars\\/s\\/0\\/664.jpg",'
        '"username":"drumminmama"}}}'
    )
    assert (
        _hipforums_status(default_db, body, 200, "drumminmama")
        == MaigretCheckStatus.CLAIMED
    )


def test_hipforums_prefix_match_is_not_claimed(default_db):
    """The autocomplete matches by prefix, so other members whose names start
    with the searched one must not count as a found account."""
    body = (
        '{"results":{"adam666":{"avatar":"styles\\/default\\/xenforo\\/avatars\\/'
        'avatar_male_s.png","username":"adam666"}}}'
    )
    assert (
        _hipforums_status(default_db, body, 200, "adam") != MaigretCheckStatus.CLAIMED
    )


def test_hipforums_unknown_name_is_available(default_db):
    body = '{"results":[]}'
    assert (
        _hipforums_status(default_db, body, 200, "d8f0a9c3b1e2")
        == MaigretCheckStatus.AVAILABLE
    )


def test_hipforums_configuration(default_db):
    site = default_db.sites_dict["Hipforums"]
    assert not site.disabled
    assert site.engine is None
    assert site.url_probe == (
        "https://www.hipforums.com/forum/members/find?q={username}&_xfResponseType=json"
    )
    assert site.presense_strs == ['"username":"{username}"']
    assert site.absence_strs == ['{"results":[]}']


def _payload_strings(value):
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return [s for item in value for s in _payload_strings(item)]
    return [value] if isinstance(value, str) else []


def test_payload_braces_are_escaped_for_released_versions(default_db):
    """Maigret 0.6.7 and older run payloads through str.format and download this
    same database, so any brace other than {username} has to be doubled."""
    broken = []
    for site in default_db.sites:
        for template in _payload_strings(site.request_payload):
            try:
                template.format(username="alice")
            except (AttributeError, IndexError, KeyError, TypeError, ValueError):
                broken.append(site.name)
    assert not broken, f"Double the braces in requestPayload: {broken}"


def _anekdotdom_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["anekdotdom.ru"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_anekdotdom_uses_message_markers(default_db):
    """anekdotdom.ru overrides DLE's status_code check with body markers so a
    soft-200 response cannot be reported as a claimed account (#4089)."""
    site = default_db.sites_dict["anekdotdom.ru"]
    assert not site.disabled
    assert site.check_type == "message"
    assert "Данные пользователя" in site.presense_strs
    assert "Пользователь с таким именем не найден." in site.absence_strs


def test_anekdotdom_existing_user_is_claimed(default_db):
    body = '<a href="#profile"><i class="fa fa-user"></i> Данные пользователя</a>'
    assert _anekdotdom_status(default_db, body, 200, "admin") == MaigretCheckStatus.CLAIMED


def test_anekdotdom_missing_user_is_available(default_db):
    body = "<b>Внимание! Обнаружена ошибка</b><br><br>Пользователь с таким именем не найден."
    assert (
        _anekdotdom_status(default_db, body, 200, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_anekdotdom_soft_200_without_marker_is_not_claimed(default_db):
    body = "<html><body>Access check</body></html>"
    assert (
        _anekdotdom_status(default_db, body, 200, "noonewouldeverusethis7")
        != MaigretCheckStatus.CLAIMED
    )


def test_codesaya_disabled_static_archive(default_db):
    """codesaya.com serves an identical HTTP 200 static shell for every /u/ URL
    and resolves profiles client-side via FNV-1a sharded JSON files (#4075)."""
    site = default_db.sites_dict["codesaya.com"]
    assert site.disabled is True


def test_kinopchel_disabled_repurposed_domain(default_db):
    """kinopchel.lol no longer hosts a DLE site; every URL returns the same
    HTTP 200 SPA shell (#4074)."""
    site = default_db.sites_dict["kinopchel.lol"]
    assert site.disabled is True


def test_erpstuff_configuration(default_db):
    """erpstuff.com uses English phpBB search markers and claimed user admin
    while documenting its Cloudflare protection (#4073)."""
    site = default_db.sites_dict["erpstuff.com"]
    assert not site.disabled
    assert site.username_claimed == "admin"
    assert 'class="postprofile"' in site.presense_strs
    assert "No suitable matches were found." in site.absence_strs
    assert "cf_js_challenge" in site.protection


def _erpstuff_status(default_db, body, http_status, username):
    from unittest.mock import Mock

    from maigret.checking import process_site_result

    site = default_db.sites_dict["erpstuff.com"]
    fields = dict(
        urlMain=site.url_main,
        urlSubpath=site.url_subpath,
        username=username,
    )
    info = {
        "username": username,
        "parsing_enabled": False,
        "url_user": site.url.format(**fields),
    }
    out = process_site_result((body, http_status, None), Mock(), Mock(), info, site)
    return out["status"].status


def test_erpstuff_existing_user_is_claimed(default_db):
    body = '<dl class="postprofile"><dt><a href="./memberlist.php?mode=viewprofile">admin</a></dt></dl>'
    assert _erpstuff_status(default_db, body, 200, "admin") == MaigretCheckStatus.CLAIMED


def test_erpstuff_missing_user_is_available(default_db):
    body = '<div class="panel"><p>No suitable matches were found.</p></div>'
    assert (
        _erpstuff_status(default_db, body, 200, "noonewouldeverusethis7")
        == MaigretCheckStatus.AVAILABLE
    )


def test_erpstuff_soft_200_without_marker_is_not_claimed(default_db):
    body = "<html><body>Checking your browser before accessing.</body></html>"
    assert (
        _erpstuff_status(default_db, body, 200, "noonewouldeverusethis7")
        != MaigretCheckStatus.CLAIMED
    )
