"""The database load path reports a bad document as a ValueError naming the
problem, not as a raw AttributeError from deep inside the loader.

A user's --db file is the one input maigret is asked to trust whole: a
hand-edited or truncated database used to surface as `'list' object has no
attribute 'get'`, which names neither the file nor the site.
"""

import json

import pytest

from maigret.sites import MaigretDatabase

VALID_SITE = {"urlMain": "https://example.com/{username}", "checkType": "message"}


def load(doc):
    return MaigretDatabase().load_from_str(json.dumps(doc))


def test_a_json_array_is_refused_with_a_message_about_the_document():
    with pytest.raises(ValueError) as e:
        load([])
    assert "object" in str(e.value).lower()


def test_json_null_is_refused_with_a_message_about_the_document():
    with pytest.raises(ValueError) as e:
        load(None)
    assert "object" in str(e.value).lower()


def test_a_sites_value_that_is_not_an_object_is_refused():
    with pytest.raises(ValueError) as e:
        load({"sites": ["GitHub"], "engines": {}, "tags": []})
    assert "sites" in str(e.value)


def test_a_null_site_entry_names_the_site():
    with pytest.raises(ValueError) as e:
        load({"sites": {"GitHub": None}, "engines": {}, "tags": []})
    assert "GitHub" in str(e.value)


def test_an_unknown_engine_names_the_engine_and_the_site():
    with pytest.raises(ValueError) as e:
        load({"sites": {"GitHub": {**VALID_SITE, "engine": "NoSuchEngine"}}, "engines": {}, "tags": []})
    message = str(e.value)
    assert "NoSuchEngine" in message
    assert "GitHub" in message
    assert "unknown" in message.lower()


def test_an_engines_value_that_is_not_an_object_is_refused():
    with pytest.raises(ValueError) as e:
        load({"sites": {}, "engines": ["Mastodon"], "tags": []})
    assert "engines" in str(e.value)


def test_a_valid_document_still_loads():
    db = load({"sites": {"GitHub": VALID_SITE}, "engines": {}, "tags": ["coding"]})
    assert [s.name for s in db.sites] == ["GitHub"]
