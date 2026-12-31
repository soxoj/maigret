"""Filtering sites by main URL (--site / web Settings site picker)."""

import logging
import pytest

from maigret.sites import MaigretDatabase


def _sample_db():
    db = MaigretDatabase()
    db.load_from_json(
        {
            "sites": {
                "GitHub": {
                    "url": "https://github.com/{username}",
                    "urlMain": "https://github.com/",
                    "checkType": "status_code",
                    "alexaRank": 100,
                },
                "GitLab": {
                    "url": "https://gitlab.com/{username}",
                    "urlMain": "https://gitlab.com/",
                    "checkType": "status_code",
                    "alexaRank": 200,
                },
            },
            "engines": {},
            "tags": [],
        }
    )
    return db


def test_ranked_sites_dict_matches_url_main_with_and_without_trailing_slash():
    db = _sample_db()
    assert list(db.ranked_sites_dict(names=["https://github.com/"])) == ["GitHub"]
    assert list(db.ranked_sites_dict(names=["https://github.com"])) == ["GitHub"]
    assert list(db.ranked_sites_dict(names=["HTTPS://GITLAB.COM/"])) == ["GitLab"]
    assert list(db.ranked_sites_dict(names=["/", ""])) == []


def test_web_api_sites_url_selection_matches_in_search(tmp_path):
    from maigret.web import app as web_app

    db = _sample_db()
    db_file = tmp_path / "data.json"
    db.save_to_file(str(db_file))
    old_db_file = web_app.app.config["MAIGRET_DB_FILE"]
    try:
        web_app.app.config["MAIGRET_DB_FILE"] = str(db_file)
        client = web_app.app.test_client()
        resp = client.get("/api/sites")
        assert resp.status_code == 200
        offered = resp.get_json()["sites"]
        assert "https://github.com/" in offered
        matched = db.ranked_sites_dict(names=["https://github.com/"], disabled=False)
        assert list(matched) == ["GitHub"]
    finally:
        web_app.app.config["MAIGRET_DB_FILE"] = old_db_file


@pytest.mark.asyncio
async def test_cli_site_flag_accepts_url_main_without_unknown_warning(
    tmp_path, monkeypatch, capsys
):
    from maigret import maigret as cli

    called = {}

    async def fake_maigret(*args, **kwargs):
        called["site_dict"] = kwargs.get("site_dict") or (args[1] if len(args) > 1 else {})
        return {}

    monkeypatch.setattr(cli, "maigret", fake_maigret)
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        [
            "maigret",
            "alice",
            "--site",
            "https://github.com",
            "--no-color",
            "--no-autoupdate",
            "--no-progressbar",
        ],
    )

    await cli.main()

    captured = capsys.readouterr()
    combined = captured.out + captured.err
    assert "Unknown site:" not in combined
    assert "No sites to check, exiting!" not in combined
    assert any(name.lower() == "github" for name in called.get("site_dict", {}))


def test_ranked_sites_dict_does_not_match_plain_name_with_trailing_slash():
    db = _sample_db()
    assert list(db.ranked_sites_dict(names=["GitHub/"])) == []
