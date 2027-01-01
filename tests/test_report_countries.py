"""Country detection from extracted profile data in the report context."""

import pytest

from maigret.report import generate_report_context
from maigret.result import MaigretCheckResult, MaigretCheckStatus
from maigret.sites import MaigretSite


def _context(**ids_data):
    result = MaigretCheckResult(
        "alice",
        "Site",
        "https://site.example/alice",
        MaigretCheckStatus.CLAIMED,
        ids_data=ids_data,
    )
    results = {
        "Site": {
            "username": "alice",
            "parsing_enabled": True,
            "url_main": "https://site.example/",
            "url_user": "https://site.example/alice",
            "status": result,
            "http_status": 200,
            "is_similar": False,
            "rank": 1,
            "site": MaigretSite("Site", {}),
        }
    }
    return generate_report_context([("alice", "username", results)])


@pytest.mark.parametrize(
    "field, value, expected",
    [
        ("country", "US", [("us", 1)]),
        ("country", "Germany", [("de", 1)]),
        ("country", ["Germany", "France"], [("de", 1)]),
        # Nigeria has a Niger State, and Curaçao is also a subdivision of NL
        ("country", "Niger", [("ne", 1)]),
        ("country", "Nigeria", [("ng", 1)]),
        ("country", "Curaçao", [("cw", 1)]),
        # not an exact ISO name, still found by the fuzzy search
        ("country", "Russia", [("ru", 1)]),
        # former names that sites such as Mixcloud still send
        ("country", "Turkey", [("tr", 1)]),
        ("country", "Cape Verde", [("cv", 1)]),
        ("country", "Swaziland", [("sz", 1)]),
        ("country", "Macedonia, Republic of", [("mk", 1)]),
        # extractors such as chess.com or the Bunq.me one fill country_code
        ("country_code", "US", [("us", 1)]),
        ("country_code", "gb", [("gb", 1)]),
        # a locale carries the region after the language
        ("locale", "en_US", [("us", 1)]),
        ("locale", "pt-BR", [("br", 1)]),
        ("country", "Atlantis", []),
        ("country", "", []),
        ("country", 12, []),
        ("country_code", None, []),
    ],
)
def test_report_context_detects_country(field, value, expected):
    assert _context(**{field: value})["countries_tuple_list"] == expected
