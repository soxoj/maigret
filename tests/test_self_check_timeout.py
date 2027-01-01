"""--self-check must forward --timeout instead of hardcoding 30 seconds."""

import asyncio
import logging
import pytest

from maigret import checking
from maigret.result import MaigretCheckResult, MaigretCheckStatus
from maigret.sites import MaigretDatabase, MaigretSite


def _make_site():
    return MaigretSite(
        "Example",
        {
            "url": "https://example.com/{username}",
            "urlMain": "https://example.com/",
            "checkType": "status_code",
            "usernameClaimed": "alice",
            "usernameUnclaimed": "nobody_xyz",
        },
    )


def _fake_maigret(recorded_timeouts):
    async def fake(*args, **kwargs):
        recorded_timeouts.append(kwargs.get("timeout"))
        username = kwargs["username"]
        site_name = next(iter(kwargs["site_dict"]))
        status = (
            MaigretCheckStatus.CLAIMED
            if username == "alice"
            else MaigretCheckStatus.AVAILABLE
        )
        return {
            site_name: {
                "status": MaigretCheckResult(
                    username, site_name, f"https://example.com/{username}", status
                )
            }
        }

    return fake


@pytest.mark.asyncio
async def test_site_self_check_forwards_timeout(monkeypatch):
    timeouts = []
    monkeypatch.setattr(checking, "maigret", _fake_maigret(timeouts))
    site = _make_site()
    db = MaigretDatabase()

    await checking.site_self_check(
        site,
        logging.getLogger("test"),
        asyncio.Semaphore(1),
        db,
        silent=True,
        timeout=7,
    )

    assert timeouts == [7, 7]


@pytest.mark.asyncio
async def test_self_check_forwards_timeout_and_defaults_to_30(monkeypatch):
    timeouts = []
    monkeypatch.setattr(checking, "maigret", _fake_maigret(timeouts))
    site = _make_site()
    db = MaigretDatabase()

    await checking.self_check(
        db,
        {site.name: site},
        logging.getLogger("test"),
        silent=True,
        no_progressbar=True,
        timeout=12,
    )
    assert timeouts == [12, 12]

    timeouts.clear()
    await checking.self_check(
        db,
        {site.name: site},
        logging.getLogger("test"),
        silent=True,
        no_progressbar=True,
    )
    assert timeouts == [30, 30]


@pytest.mark.asyncio
async def test_cli_self_check_passes_timeout_flag(tmp_path, monkeypatch):
    from maigret import maigret as cli

    seen = {}

    async def fake_self_check(*args, **kwargs):
        seen["timeout"] = kwargs.get("timeout")
        return {"needs_update": False, "results": [], "total_issues": 0}

    monkeypatch.setattr(cli, "self_check", fake_self_check)
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        [
            "maigret",
            "--self-check",
            "--timeout",
            "7",
            "--site",
            "GitHub",
            "--no-color",
            "--no-autoupdate",
            "--no-progressbar",
        ],
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 0
    assert seen["timeout"] == 7
