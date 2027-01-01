"""A site naming an engine the database does not carry is a reference error.

A hand-edited or cut-short `--db` file can name an engine that is not in its
`engines` block. That used to surface as `Missing attribute 'NoSuchEngine'`,
which reads as if the engine definition were merely incomplete; the load path
now says which site names which unknown engine.
"""

import json

import pytest

from maigret.sites import MaigretDatabase

VALID_SITE = {"urlMain": "https://example.com/{username}", "checkType": "message"}


def load(doc):
    return MaigretDatabase().load_from_str(json.dumps(doc))


def test_an_unknown_engine_names_the_engine_and_the_site():
    with pytest.raises(ValueError) as e:
        load(
            {
                "sites": {"GitHub": {**VALID_SITE, "engine": "NoSuchEngine"}},
                "engines": {},
                "tags": [],
            }
        )
    message = str(e.value)
    assert "NoSuchEngine" in message
    assert "GitHub" in message
    assert "unknown" in message.lower()


def test_a_valid_document_still_loads():
    db = load({"sites": {"GitHub": VALID_SITE}, "engines": {}, "tags": ["coding"]})
    assert [s.name for s in db.sites] == ["GitHub"]
