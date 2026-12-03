from maigret.sites import MaigretDatabase
from utils.add_tags import pick_site


def _db():
    return MaigretDatabase().load_from_json(
        {
            "engines": {},
            "sites": {
                "Example": {
                    "url": "https://example.com/{username}",
                    "urlMain": "https://example.com",
                    "usernameClaimed": "claimed",
                    "usernameUnclaimed": "unclaimed",
                    "tags": ["coding"],
                }
            },
        }
    )


def test_pick_site_returns_none_when_nothing_matches():
    assert pick_site(_db(), "NoSuchSite") is None


def test_pick_site_finds_by_name():
    assert pick_site(_db(), "Example").name == "Example"
