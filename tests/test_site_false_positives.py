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
