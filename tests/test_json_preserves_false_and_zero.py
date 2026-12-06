"""The save path must not treat ``false`` or ``0`` as "empty".

Every database save goes through ``MaigretSite.json``, which used to skip any
value ``in (False, "", [], {}, None, sys.maxsize, "username")``. ``in``
compares with ``==``, so that filter deleted:

* a ``false`` a site sets to override an engine's ``true`` (the override
  worked at runtime and vanished from data.json on the next save),
* a real ``0`` or ``0.0`` anywhere (``0 == False``).

Defaults are still not written: a value is dropped when it matches the class
default AND the engine (if any) does not say otherwise.
"""

import json

from maigret.sites import MaigretDatabase, MaigretEngine, MaigretSite


def _db_with_engine(tmp_path, engine_site, site_entry):
    data = {
        'engines': {'TestEngine': {'site': engine_site}},
        'sites': {'Example': site_entry},
    }
    path = tmp_path / 'db.json'
    path.write_text(json.dumps(data))
    return MaigretDatabase().load_from_path(str(path))


def test_false_overriding_engine_true_survives_save(tmp_path):
    db = _db_with_engine(
        tmp_path,
        {'ignore403': True},
        {
            'name': 'Example',
            'urlMain': 'https://example.com',
            'url': 'https://example.com/{username}',
            'engine': 'TestEngine',
            'ignore403': False,
        },
    )
    site = db.sites_dict['Example']
    assert site.ignore403 is False  # runtime already worked
    saved = site.strip_engine_data().json
    assert saved.get('ignore403') is False  # and now the save keeps it


def test_restatement_of_engine_false_is_still_dropped(tmp_path):
    db = _db_with_engine(
        tmp_path,
        {'ignore403': False},
        {
            'name': 'Example',
            'urlMain': 'https://example.com',
            'url': 'https://example.com/{username}',
            'engine': 'TestEngine',
            'ignore403': False,
        },
    )
    saved = db.sites_dict['Example'].strip_engine_data().json
    assert 'ignore403' not in saved


def test_plain_default_false_is_still_dropped():
    site = MaigretSite(
        'Example',
        {
            'urlMain': 'https://example.com',
            'url': 'https://example.com/{username}',
            'disabled': False,
        },
    )
    assert 'disabled' not in site.json


def test_zero_is_not_empty():
    # An unknown numeric field set to 0 is data, not an empty value.
    site = MaigretSite(
        'Example',
        {
            'urlMain': 'https://example.com',
            'url': 'https://example.com/{username}',
            'retryAfter': 0,
        },
    )
    assert site.json.get('retryAfter') == 0


def test_float_zero_is_not_empty():
    site = MaigretSite(
        'Example',
        {
            'urlMain': 'https://example.com',
            'url': 'https://example.com/{username}',
            'weight': 0.0,
        },
    )
    assert site.json.get('weight') == 0.0


def test_database_round_trip_keeps_false_override(tmp_path):
    db = _db_with_engine(
        tmp_path,
        {'ignore403': True},
        {
            'name': 'Example',
            'urlMain': 'https://example.com',
            'url': 'https://example.com/{username}',
            'engine': 'TestEngine',
            'ignore403': False,
        },
    )
    out = tmp_path / 'saved.json'
    db.save_to_file(str(out))
    reloaded = MaigretDatabase().load_from_path(str(out))
    assert reloaded.sites_dict['Example'].ignore403 is False


def test_full_database_round_trip_is_unchanged(tmp_path):
    # Saving the bundled database must produce the same file as before this
    # fix: the filter change preserves values, it must not add write noise.
    db = MaigretDatabase().load_from_path('maigret/resources/data.json')
    out = tmp_path / 'data.json'
    db.save_to_file(str(out))
    original = json.load(open('maigret/resources/data.json'))
    saved = json.loads(out.read_text())
    assert saved == original
