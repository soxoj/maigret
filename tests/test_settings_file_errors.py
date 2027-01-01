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
    'data',
    [
        {'recursive_search': 'true'},
        {'print_not_found': None},
        {'scan_disabled_sites': None},
        {'scan_sites_list': None},
    ],
)
def test_a_value_that_runs_on_main_is_a_warning_not_a_stop(tmp_path, data, capsys):
    # These files run on main: the flags that read them take any truthy or
    # falsy value, so refusing to start would break a working setup.
    settings, loaded, message = load(tmp_path, data)

    assert loaded is True, message
    key = next(iter(data))
    assert settings.json.get(key) == data[key]
    err = capsys.readouterr().err
    assert 'Warning' in err
    assert f"'{key}'" in err
    assert 'settings.json' in err


@pytest.mark.parametrize(
    'data',
    [
        {'cloudflare_bypass': False},
        {'tor_proxy_url': False},
        {'openai_api_key': False},
        {'db_update_meta_url': False},
    ],
)
def test_false_turns_a_string_or_object_option_off(tmp_path, data, capsys):
    # false is how people switch an option off, and every reader of these
    # options tests them for truth first, so the run is unaffected.
    settings, loaded, message = load(tmp_path, data)

    assert loaded is True, message
    key = next(iter(data))
    assert settings.json.get(key) is False
    assert f"'{key}'" in capsys.readouterr().err


@pytest.mark.parametrize('key', ['scan_sites_list', 'ignore_ids_list'])
def test_false_for_a_list_option_still_stops_the_run(tmp_path, key):
    # Iterating false raises on main too, so the stop stays.
    _, loaded, message = load(tmp_path, {key: False})

    assert loaded is False
    assert f"'{key}'" in str(message)


def test_the_warning_names_the_file_the_key_and_the_expected_type(tmp_path, capsys):
    load(tmp_path, {'recursive_search': 'true'})

    err = capsys.readouterr().err
    assert "'recursive_search'" in err
    assert 'true or false' in err
    assert '"true"' in err


def test_a_working_file_prints_no_warning(tmp_path, capsys):
    _, loaded, _ = load(tmp_path, {'timeout': 42, 'recursive_search': True})

    assert loaded is True
    assert capsys.readouterr().err == ''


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


def test_number_option_reports_a_boolean_without_stopping(tmp_path, capsys):
    # JSON true is a Python bool, which is also an int, and it has always been
    # read as 1 here, so it warns instead of ending the run.
    settings, loaded, message = load(tmp_path, {'timeout': True})

    assert loaded is True, message
    assert settings.json.get('timeout') is True
    assert "'timeout'" in capsys.readouterr().err


@pytest.mark.parametrize(
    'data',
    [
        {'reports_path': 5},
        {'openai_model': ['gpt-4o']},
        {'cloudflare_bypass': 'on'},
        {'timeout': ['abc']},
    ],
)
def test_values_that_cannot_be_used_at_all_still_stop_the_run(tmp_path, data):
    # A path that is a number, a string option that is a list, a mapping that
    # is a string, a number option that is a list: each one breaks the run
    # today as well, so the stop stays.
    _, loaded, message = load(tmp_path, data)

    assert loaded is False
    key = next(iter(data))
    assert f"'{key}'" in str(message)


def test_a_list_option_given_a_string_warns_instead(tmp_path, capsys):
    # Iterating a string does not crash, so main runs; the message is new only.
    settings, loaded, message = load(tmp_path, {'ignore_ids_list': 'alice'})

    assert loaded is True, message
    assert settings.json.get('ignore_ids_list') == 'alice'
    assert "'ignore_ids_list'" in capsys.readouterr().err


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
    not hasattr(os, 'geteuid') or os.geteuid() == 0,
    reason='needs POSIX permissions, and root can read anyway',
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
