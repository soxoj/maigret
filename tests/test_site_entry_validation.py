"""A site entry the checker cannot honour is rejected when the database loads.

Every case here used to load without complaint and then fail somewhere the
entry cannot be seen from: a null url crashed the URL regexp builder with a
TypeError naming no site, a string alexaRank crashed the ranking sort, a
string presenseStrs made the check look for single characters, and a
misspelled checkType only failed once a scan reached that site.
"""

import json
from pathlib import Path

import pytest

from maigret.sites import MaigretDatabase, SiteEntryError


REPO_ROOT = Path(__file__).resolve().parent.parent
BUNDLED_DB = REPO_ROOT / "maigret" / "resources" / "data.json"

GOOD_ENTRY = {
    "url": "https://example.test/users/{}",
    "urlMain": "https://example.test",
    "checkType": "status_code",
    "tags": ["test"],
    "alexaRank": 1000,
}


def load(entry, name="Example", engines=None):
    payload = {"sites": {name: entry}, "engines": engines or {}}
    return MaigretDatabase().load_from_str(json.dumps(payload))


def test_a_good_entry_loads():
    database = load(GOOD_ENTRY)

    assert [site.name for site in database.sites] == ["Example"]
    assert database.sites[0].check_type == "status_code"


@pytest.mark.parametrize(
    "field, value, expected",
    [
        ("url", None, "url must be a non-empty string"),
        ("url", "https://example.test", "no {} or {username} placeholder"),
        ("urlMain", 5, "urlMain must be a string"),
        ("tags", "social", "tags must be a list of strings"),
        ("tags", [1, 2], "tags must be a list of strings"),
        ("presenseStrs", "hello", "presenseStrs must be a list of strings"),
        ("alexaRank", "high", "alexaRank must be an integer"),
        ("checkType", "status", "checkType must be one of"),
        ("regexCheck", "^(abc$", "regexCheck is not a valid regular expression"),
    ],
)
def test_a_broken_entry_is_skipped_by_name_and_the_rest_load(field, value, expected, capsys):
    # One unusable entry must not cost the whole database: it is named in a
    # warning and skipped, and every other site still loads.
    entry = dict(GOOD_ENTRY)
    entry[field] = value
    payload = {"sites": {"Example": entry, "Other": dict(GOOD_ENTRY)}, "engines": {}}

    database = MaigretDatabase().load_from_str(json.dumps(payload))

    assert [site.name for site in database.sites] == ["Other"]
    # Printed, not logged: the default log level would hide a warning.
    warnings = capsys.readouterr().err
    assert "Example" in warnings
    assert expected in warnings


def test_a_broken_entry_does_not_stop_a_later_one():
    # The skip happens per entry, not per file: a bad entry in the middle of
    # the database leaves the entries after it alone.
    payload = {
        "sites": {
            "First": dict(GOOD_ENTRY),
            "Broken": dict(GOOD_ENTRY, urlMain=5),
            "Last": dict(GOOD_ENTRY),
        },
        "engines": {},
    }

    database = MaigretDatabase().load_from_str(json.dumps(payload))

    assert [site.name for site in database.sites] == ["First", "Last"]


def test_a_message_check_may_ask_for_a_head_request():
    # The checker sends HEAD only for status_code checks, so the flag is
    # harmless on a message check: the request is a normal GET and the body is
    # read. Photobucket's entry is kept for that reason.
    entry = dict(GOOD_ENTRY, checkType="message", requestHeadOnly=True)

    database = load(entry)

    assert database.sites[0].request_head_only is True


def test_a_head_request_on_a_status_code_check_is_allowed():
    # lightstalking.com answers by status code, which a HEAD request carries.
    entry = dict(GOOD_ENTRY, requestHeadOnly=True)

    assert load(entry).sites[0].request_head_only is True


def test_a_url_probe_counts_as_a_username_placeholder():
    # Discord and the XenForo forums publish a bare profile URL and check a
    # separate probe endpoint; that is a working entry, not a broken one.
    entry = {
        "url": "https://example.test",
        "urlMain": "https://example.test",
        "urlProbe": "https://example.test/api/lookup?name={username}",
        "checkType": "status_code",
    }

    assert load(entry).sites[0].url_probe.endswith("{username}")


def test_an_engine_field_is_held_to_the_same_rules(capsys):
    engines = {"Engine": {"site": {"checkType": "statuss"}}}
    entry = {"url": "https://example.test/{}", "urlMain": "https://example.test"}

    database = load(dict(entry, engine="Engine"), engines=engines)

    assert database.sites == []
    assert "checkType must be one of" in capsys.readouterr().err


def test_a_skipped_entry_is_written_back_unchanged(tmp_path):
    # A typo in a custom database used to delete the site on the next save:
    # the entry is kept as it was and written out with the rest.
    broken = dict(GOOD_ENTRY, urlMain=5)
    payload = {"sites": {"Good": dict(GOOD_ENTRY), "Typo": broken}, "engines": {}}
    database = MaigretDatabase().load_from_str(json.dumps(payload))

    assert [site.name for site in database.sites] == ["Good"]

    out = tmp_path / "db.json"
    database.save_to_file(str(out))
    saved = json.loads(out.read_text(encoding="utf-8"))

    assert saved["sites"]["Typo"] == broken
    assert saved["sites"]["Good"]["url"] == GOOD_ENTRY["url"]


def test_a_saved_database_keeps_the_original_entry_order(tmp_path):
    payload = {
        "sites": {
            "First": dict(GOOD_ENTRY),
            "Broken": dict(GOOD_ENTRY, urlMain=5),
            "Last": dict(GOOD_ENTRY),
        },
        "engines": {},
    }
    database = MaigretDatabase().load_from_str(json.dumps(payload))

    out = tmp_path / "db.json"
    database.save_to_file(str(out))

    assert list(json.loads(out.read_text(encoding="utf-8"))["sites"]) == [
        "First",
        "Broken",
        "Last",
    ]


def test_a_database_with_no_bad_entries_saves_as_before(tmp_path):
    payload = {"sites": {"One": dict(GOOD_ENTRY)}, "engines": {}}
    database = MaigretDatabase().load_from_str(json.dumps(payload))

    out = tmp_path / "db.json"
    database.save_to_file(str(out))

    assert list(json.loads(out.read_text(encoding="utf-8"))["sites"]) == ["One"]


def test_a_saved_database_reloads():
    database = load(GOOD_ENTRY)
    saved = json.dumps(
        {"sites": {site.name: site.json for site in database.sites}, "engines": {}}
    )

    reloaded = MaigretDatabase().load_from_str(saved)

    assert reloaded.sites[0].url == GOOD_ENTRY["url"]


@pytest.mark.parametrize(
    "data, message",
    [
        ([], "root must be an object"),
        ({"sites": [], "engines": {}, "tags": []}, "'sites' must be an object"),
        ({"sites": {}, "engines": [], "tags": []}, "'engines' must be an object"),
        ({"sites": {}, "engines": {}, "tags": {}}, "'tags' must be a list"),
        (
            {"sites": {"A": "x"}, "engines": {}, "tags": []},
            "site A: the entry must be an object",
        ),
        (
            {"sites": {}, "engines": {"E": 5}, "tags": []},
            "engine E: the entry must be an object",
        ),
    ],
)
def test_a_database_of_the_wrong_shape_is_reported_before_anything_loads(data, message):
    db = MaigretDatabase()

    with pytest.raises(ValueError, match=message):
        db.load_from_json(data)

    assert db.sites == [] and db.engines == [] and db._tags == []


def test_a_valid_database_still_loads_after_the_shape_check():
    db = MaigretDatabase().load_from_json(
        {
            "sites": {"A": dict(GOOD_ENTRY)},
            "engines": {},
            "tags": ["x"],
        }
    )

    assert [s.name for s in db.sites] == ["A"]


def test_a_regexp_that_does_not_compile_is_skipped_not_raised(capsys):
    # The regexp is compiled in update_detectors() before validate() runs, so
    # an unhandled re.error ended the whole load with no site name.
    entry = dict(GOOD_ENTRY, regexCheck="(")
    payload = {"sites": {"Broken": entry, "Other": dict(GOOD_ENTRY)}, "engines": {}}

    database = MaigretDatabase().load_from_str(json.dumps(payload))

    assert [site.name for site in database.sites] == ["Other"]
    err = capsys.readouterr().err
    assert "Broken" in err
    assert "regexCheck" in err
