"""A bad settings file must say which file, which key, and what went wrong.

Before this, a wrong-typed value was applied to the argparse defaults, so the
run died blaming a command-line flag the user never passed
(``maigret: error: argument --timeout: Timeout 'abc' must be a number.``),
and a settings file that could not be read was reported as broken JSON.
"""

import json
import os
import stat

import pytest

from maigret.settings import Settings, SETTINGS_FILES_PATHS

BUNDLED = SETTINGS_FILES_PATHS[0]


def write(tmp_path, data, name='settings.json', encoding='utf-8'):
    filename = tmp_path / name
    if isinstance(data, bytes):
        filename.write_bytes(data)
    else:
        filename.write_text(json.dumps(data), encoding=encoding)
    return str(filename)


def load(tmp_path, data):
    filename = write(tmp_path, data)
    settings = Settings()
    loaded, message = settings.load([BUNDLED, filename])
    return settings, loaded, message


def test_wrong_typed_value_names_the_file_and_the_key(tmp_path):
    settings, loaded, message = load(tmp_path, {'timeout': 'abc'})

    assert loaded is False
    assert isinstance(message, ValueError)
    assert 'settings.json' in str(message)
    assert "'timeout'" in str(message)
    assert 'number' in str(message)
    # the bad value is not applied: the shipped default stands
    assert settings.json.get('timeout') == 30


@pytest.mark.parametrize(
    'value',
    ['yes', 'true', None],
)
def test_boolean_option_must_be_a_boolean(tmp_path, value):
    settings, loaded, message = load(tmp_path, {'recursive_search': value})

    assert loaded is False
    assert "'recursive_search'" in str(message)
    assert 'true or false' in str(message)
    assert settings.json.get('recursive_search') is True


@pytest.mark.parametrize('value', [0, 1])
def test_boolean_written_as_zero_or_one_still_loads(tmp_path, value):
    # 0/1 is how these files have always been written in practice, so it keeps
    # working: only a value that cannot be read as a boolean is reported.
    _, loaded, message = load(tmp_path, {'recursive_search': value})

    assert loaded is True, message


def test_a_number_in_quotes_still_loads(tmp_path):
    # A file that runs on main must keep running: "60" reads as a number.
    settings, loaded, message = load(tmp_path, {'timeout': '60'})

    assert loaded is True, message
    assert settings.json.get('timeout') == '60'


def test_a_file_with_a_quoted_number_and_a_zero_one_boolean_loads(tmp_path):
    # The exact file from the review thread: both spellings in one settings file.
    settings, loaded, message = load(tmp_path, {'timeout': '60', 'recursive_search': 1})

    assert loaded is True, message
    assert settings.json.get('timeout') == '60'
    assert settings.json.get('recursive_search') == 1


def test_a_number_that_cannot_be_read_is_still_reported(tmp_path):
    settings, loaded, message = load(tmp_path, {'timeout': 'abc'})

    assert loaded is False
    assert 'settings.json' in str(message)
    assert "'timeout'" in str(message)
    assert 'must be a number' in str(message)
    assert settings.json.get('timeout') == 30


def test_number_option_rejects_a_boolean(tmp_path):
    # JSON true is a Python bool, which is also an int: the check has to be
    # explicit or ``{"timeout": true}`` slips through as 1.
    _, loaded, message = load(tmp_path, {'timeout': True})

    assert loaded is False
    assert "'timeout'" in str(message)


@pytest.mark.parametrize(
    'data',
    [
        {'reports_path': 5},
        {'openai_model': ['gpt-4o']},
        {'ignore_ids_list': 'alice'},
        {'cloudflare_bypass': 'on'},
    ],
)
def test_other_option_types_are_checked(tmp_path, data):
    _, loaded, message = load(tmp_path, data)

    assert loaded is False
    key = next(iter(data))
    assert f"'{key}'" in str(message)


def test_unknown_keys_are_still_accepted(tmp_path):
    """Only the options Maigret ships with are type-checked, so a settings file
    can carry anything else without being rejected."""
    settings, loaded, _ = load(tmp_path, {'arbitrary': ['a', 'b']})

    assert loaded is True
    assert settings.json['arbitrary'] == ['a', 'b']


def test_valid_values_still_load(tmp_path):
    settings, loaded, _ = load(
        tmp_path, {'timeout': 42, 'recursive_search': False, 'proxy_url': None}
    )

    assert loaded is True
    assert settings.timeout == 42
    assert settings.recursive_search is False
    assert settings.proxy_url is None


@pytest.mark.skipif(
    os.geteuid() == 0, reason='root can read a file with no permission bits'
)
def test_unreadable_file_is_not_reported_as_broken_json(tmp_path):
    filename = write(tmp_path, {'timeout': 42})
    os.chmod(filename, 0)
    try:
        settings = Settings()
        loaded, message = settings.load([BUNDLED, filename])
    finally:
        os.chmod(filename, stat.S_IRUSR | stat.S_IWUSR)

    assert loaded is False
    assert 'parsing json' not in str(message)
    assert 'read' in str(message).lower()
    assert 'settings.json' in str(message)


def test_file_that_is_not_utf8_is_reported_as_an_encoding_problem(tmp_path):
    filename = write(
        tmp_path, b'{"timeout": 30, "reports_path": "caf\xe9"}', name='latin.json'
    )

    settings = Settings()
    loaded, message = settings.load([BUNDLED, filename])

    assert loaded is False
    assert 'UTF-8' in str(message)
    assert 'latin.json' in str(message)


def test_malformed_json_still_reports_a_parse_problem(tmp_path):
    filename = tmp_path / 'settings.json'
    filename.write_text('{not json', encoding='utf-8')

    settings = Settings()
    loaded, message = settings.load([BUNDLED, str(filename)])

    assert loaded is False
    assert 'parsing json' in str(message)
    assert 'settings.json' in str(message)


@pytest.mark.parametrize('value', [None, [], ['timeout'], 'timeout', 7, 1.5, True])
def test_non_object_settings_still_require_an_object(tmp_path, value):
    settings = Settings()
    loaded, message = settings.load([BUNDLED, write(tmp_path, value)])

    assert loaded is False
    assert 'object' in str(message)


def test_missing_files_are_not_an_error(tmp_path):
    settings = Settings()
    loaded, message = settings.load([BUNDLED, str(tmp_path / 'absent.json')])

    assert loaded is True
    assert isinstance(message, str)
