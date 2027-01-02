"""--web must forward --dns-resolver and --cookies-jar-file into the Flask app."""

import logging
import pytest


def _write_netscape_cookies(path):
    path.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")


@pytest.mark.asyncio
async def test_cli_web_forwards_dns_resolver_and_cookie_file(tmp_path, monkeypatch):
    from maigret import maigret as cli
    from maigret.web import app as web_app

    cookie_file = tmp_path / "custom_cookies.txt"
    _write_netscape_cookies(cookie_file)

    ran = {}
    monkeypatch.setattr(web_app.app, "run", lambda **kw: ran.update(kw))
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        [
            "maigret",
            "--web",
            "--dns-resolver",
            "threaded",
            "--cookies-jar-file",
            str(cookie_file),
            "--no-color",
            "--no-autoupdate",
        ],
    )

    old_cookies = web_app.app.config.get("COOKIES_FILE")
    old_dns = web_app.app.config.get("DNS_RESOLVER")
    old_db = web_app.app.config.get("MAIGRET_DB_FILE")
    try:
        await cli.main()
        assert ran.get("port") == 5000
        assert web_app.app.config["DNS_RESOLVER"] == "threaded"
        assert web_app.app.config["COOKIES_FILE"] == str(cookie_file)
    finally:
        web_app.app.config["COOKIES_FILE"] = old_cookies
        if old_dns is None:
            web_app.app.config.pop("DNS_RESOLVER", None)
        else:
            web_app.app.config["DNS_RESOLVER"] = old_dns
        web_app.app.config["MAIGRET_DB_FILE"] = old_db


@pytest.mark.asyncio
async def test_cli_web_preserves_default_cookies_file_when_flag_omitted(
    tmp_path, monkeypatch
):
    from maigret import maigret as cli
    from maigret.web import app as web_app

    monkeypatch.setattr(web_app.app, "run", lambda **kw: None)
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        [
            "maigret",
            "--web",
            "--no-color",
            "--no-autoupdate",
        ],
    )

    old_cookies = web_app.app.config.get("COOKIES_FILE")
    old_dns = web_app.app.config.get("DNS_RESOLVER")
    old_db = web_app.app.config.get("MAIGRET_DB_FILE")
    try:
        web_app.app.config["COOKIES_FILE"] = "cookies.txt"
        await cli.main()
        assert web_app.app.config["COOKIES_FILE"] == "cookies.txt"
        assert web_app.app.config["DNS_RESOLVER"] == "async"
    finally:
        web_app.app.config["COOKIES_FILE"] = old_cookies
        if old_dns is None:
            web_app.app.config.pop("DNS_RESOLVER", None)
        else:
            web_app.app.config["DNS_RESOLVER"] = old_dns
        web_app.app.config["MAIGRET_DB_FILE"] = old_db


@pytest.mark.asyncio
async def test_web_maigret_search_passes_configured_dns_resolver(tmp_path, monkeypatch):
    import maigret
    from maigret.sites import MaigretDatabase
    from maigret.web import app as web_app

    db = MaigretDatabase()
    db.load_from_json(
        {
            "sites": {
                "Example": {
                    "url": "https://example.com/{username}",
                    "urlMain": "https://example.com/",
                    "checkType": "status_code",
                    "alexaRank": 100,
                }
            },
            "engines": {},
            "tags": [],
        }
    )
    db_file = tmp_path / "data.json"
    db.save_to_file(str(db_file))

    seen = {}

    async def fake_search(*args, **kwargs):
        seen["dns_resolver"] = kwargs.get("dns_resolver")
        return {}

    monkeypatch.setattr(maigret, "search", fake_search)

    old_db = web_app.app.config.get("MAIGRET_DB_FILE")
    old_dns = web_app.app.config.get("DNS_RESOLVER")
    try:
        web_app.app.config["MAIGRET_DB_FILE"] = str(db_file)
        web_app.app.config["DNS_RESOLVER"] = "threaded"
        await web_app.maigret_search("alice", {"top_sites": 10, "timeout": 5})
        assert seen["dns_resolver"] == "threaded"
    finally:
        web_app.app.config["MAIGRET_DB_FILE"] = old_db
        if old_dns is None:
            web_app.app.config.pop("DNS_RESOLVER", None)
        else:
            web_app.app.config["DNS_RESOLVER"] = old_dns


@pytest.mark.parametrize("ticked", [True, False])
def test_web_form_offers_the_cookies_file(tmp_path, monkeypatch, ticked):
    """The start page must have the field that turns the cookies file on, or
    --cookies-jar-file never reaches a web search."""
    import maigret.web.app as web_app

    cookie_file = tmp_path / "cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n")
    monkeypatch.setitem(web_app.app.config, "COOKIES_FILE", str(cookie_file))
    monkeypatch.setitem(web_app.app.config, "SETTINGS_FILE", str(tmp_path / "web.json"))

    page = web_app.app.test_client().get("/").get_data(as_text=True)
    assert 'name="use_cookies"' in page

    form = {"usernames": "soxoj", **({"use_cookies": "on"} if ticked else {})}
    assert web_app.parse_search_options(form)["use_cookies"] is ticked


def test_web_form_hides_the_cookies_option_without_a_file(tmp_path, monkeypatch):
    import maigret.web.app as web_app

    monkeypatch.setitem(
        web_app.app.config, "COOKIES_FILE", str(tmp_path / "missing.txt")
    )
    monkeypatch.setitem(web_app.app.config, "SETTINGS_FILE", str(tmp_path / "web.json"))

    page = web_app.app.test_client().get("/").get_data(as_text=True)
    assert 'name="use_cookies"' not in page
