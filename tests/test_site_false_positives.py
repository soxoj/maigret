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
def test_xing_uses_current_og_type_marker():
    """Xing flipped the og:type meta attribute order; the old marker never matched."""
    site = _sites()["Xing"]
    assert 'content="profile" property="og:type"' in site["presenseStrs"]
    assert 'og:type" content="profile"' not in site["presenseStrs"]


def test_opgg_sea_regions_consolidated():
    """OP.GG merged the ph/th/sg regions into SEA; one entry covers all three."""
    sites = _sites()
    for legacy in ("OP.GG LoL Phillippines", "OP.GG LoL Thailand", "OP.GG LoL Singapore"):
        assert legacy not in sites
    sea = sites["OP.GG LoL Southeast Asia"]
    assert sea["url"].endswith("region=sea")
    assert 'href="/lol/summoners/sea/' in sea["presenseStrs"]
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


def test_lesalonbeige_disabled_while_site_closed():
    """The site is closed and answers every member URL with the same
    HTTP 200 fundraising page, claimed username or not, so no profile
    check is possible until it reopens."""
    site = _sites()["lesalonbeige.fr"]
    assert site["disabled"] is True
