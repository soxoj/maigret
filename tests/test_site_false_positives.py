import json
from pathlib import Path

DATA_JSON = Path(__file__).resolve().parents[1] / "maigret" / "resources" / "data.json"


def _sites():
    with DATA_JSON.open(encoding="utf-8") as f:
        return json.load(f)["sites"]


def test_opensea_checks_profile_title_not_status_code():
    """OpenSea serves HTTP 200 for missing usernames; require the profile title."""
    site = _sites()["OpenSea"]
    assert site["checkType"] == "message"
    assert " - Profile | OpenSea" in site["presenseStrs"]


def test_kanzenshuu_forum_disabled_behind_login_wall():
    """phpBB answers every anonymous profile URL with the same HTTP 200 login
    page ("The board requires you to be registered and logged in to view
    profiles"), claimed username or not, so no anonymous check is possible."""
    site = _sites()["kanzenshuu.com/forum"]
    assert site["disabled"] is True


def test_uxlthemes_requires_a_profile_marker_not_a_status_code():
    """The bbPress engine checks the status code, but the forums answer some
    networks with a soft-200 error page for missing users; real profiles are
    the only pages carrying the bbp-user-profile marker."""
    site = _sites()["uxlthemes.com/forums"]
    assert site["checkType"] == "message"
    assert "bbp-user-profile" in site["presenseStrs"]
