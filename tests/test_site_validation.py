"""Site database entries must be validated at load time with site and field named."""

import json
import pytest

from maigret.sites import MaigretDatabase

GOOD_ENTRY = {
    "url": "https://example.test/users/{username}",
    "urlMain": "https://example.test",
    "checkType": "status_code",
}


def _load_one(entry, name="Example"):
    payload = {"sites": {name: entry}, "engines": {}, "tags": []}
    return MaigretDatabase().load_from_str(json.dumps(payload))


@pytest.mark.parametrize(
    ("overrides", "expected_field"),
    [
        ({"url": None}, "url"),
        ({"url": ""}, "url"),
        ({"url": 123}, "url"),
        ({"tags": "social"}, "tags"),
        ({"tags": [123]}, "tags"),
        ({"alexaRank": "100"}, "alexaRank"),
        ({"alexaRank": True}, "alexaRank"),
        ({"alexaRank": -1}, "alexaRank"),
        ({"checkType": "message", "presenseStrs": "hello"}, "presenseStrs"),
        ({"checkType": "message", "absenceStrs": "not found"}, "absenceStrs"),
        ({"checkType": "status"}, "checkType"),
        ({"url": "https://example.test/users/fixed"}, "url"),
        ({"checkType": "message", "requestHeadOnly": True}, "requestHeadOnly"),
        ({"checkType": "response_url", "requestHeadOnly": True}, "requestHeadOnly"),
    ],
)
def test_invalid_site_entry_rejected_with_site_and_field(overrides, expected_field):
    entry = dict(GOOD_ENTRY, **overrides)
    with pytest.raises(ValueError) as exc:
        _load_one(entry, name="BrokenSite")
    msg = str(exc.value)
    assert "BrokenSite" in msg
    assert expected_field in msg


def test_non_object_site_entry_rejected():
    payload = {"sites": {"BadShape": "not-an-object"}, "engines": {}, "tags": []}
    with pytest.raises(ValueError, match="BadShape"):
        MaigretDatabase().load_from_str(json.dumps(payload))


@pytest.mark.parametrize(
    "entry",
    [
        dict(GOOD_ENTRY, url="https://example.test/users/{}"),
        dict(
            GOOD_ENTRY,
            url="https://example.test/profile",
            urlProbe="https://example.test/api/{username}",
        ),
        dict(
            GOOD_ENTRY,
            url="https://example.test/profile",
            requestPayload={"user": "{username}"},
        ),
        dict(
            GOOD_ENTRY,
            url="https://example.test/profile",
            getParams={"u": "{username}"},
        ),
        dict(GOOD_ENTRY, checkType="status_code", requestHeadOnly=True),
    ],
)
def test_valid_site_entries_accepted(entry):
    db = _load_one(entry)
    assert len(db.sites) == 1


def test_bundled_database_passes_validation():
    db = MaigretDatabase().load_from_path("maigret/resources/data.json")
    assert len(db.sites) > 0
