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
def test_eclipse_requires_profile_marker():
    """accounts.eclipse.org returns HTTP 200 for missing users; require the profile marker."""
    site = _sites()["accounts.eclipse.org"]
    assert site["checkType"] == "message"
    assert "eclipsefdn-user-profile" in site["presenseStrs"]


def test_open_game_art_requires_profile_marker():
    """Open Game Art serves near-identical pages; require the profile marker."""
    site = _sites()["Open Game Art"]
    assert site["checkType"] == "message"
    assert "user-profile" in site["presenseStrs"]


def test_2d_3d_requires_userinfo_block():
    """2d-3d.ru returns HTTP 200 for missing users; require the userinfo block."""
    site = _sites()["2d-3d"]
    assert site["checkType"] == "message"
    assert 'class="userinfo_top"' in site["presenseStrs"]


def test_hackerrank_requires_profile_json_model():
    """Hackerrank REST probe answers 200 with an error body; require the profile model."""
    site = _sites()["Hackerrank"]
    assert site["checkType"] == "message"
    assert '"model":{"id":' in site["presenseStrs"]


def test_lobsters_requires_profile_class():
    """Lobsters serves HTTP 200 for missing users; require the profile container."""
    site = _sites()["Lobsters"]
    assert site["checkType"] == "message"
    assert 'class="profile"' in site["presenseStrs"]
def test_proshkolu_requires_profile_stats_marker():
    """Proshkolu redirects unknown URL-encoded usernames to its homepage, which
    can coincidentally contain the username; require the profile stats block."""
    site = _sites()["Proshkolu"]
    assert site["checkType"] == "message"
    assert "Просмотров:" in site["presenseStrs"]
