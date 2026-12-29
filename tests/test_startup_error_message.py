"""The startup error names the module that is missing.

A distribution build has no pip, so "pip install -U maigret" does not tell the
user which library to install (https://bugs.kali.org/view.php?id=9841). The
ImportError raised from maigret/__init__.py carries the missing module's name
instead.
"""

import builtins
import importlib
import sys

import pytest


def _reload_maigret(monkeypatch, failing_module):
    """Import maigret/__init__.py with `failing_module` unavailable."""
    real_import = builtins.__import__

    def guarded(name, *args, **kwargs):
        if name == failing_module or name.startswith(f'{failing_module}.'):
            raise ModuleNotFoundError(f"No module named '{failing_module}'", name=failing_module)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', guarded)
    saved = {name: mod for name, mod in sys.modules.items() if name == 'maigret' or name.startswith('maigret.')}
    for name in saved:
        del sys.modules[name]
    try:
        with pytest.raises(ImportError) as error:
            importlib.import_module('maigret')
    finally:
        sys.modules.update(saved)
    return error.value


def test_the_error_names_the_missing_module(monkeypatch):
    message = str(_reload_maigret(monkeypatch, 'curl_cffi'))

    assert 'curl_cffi' in message
    assert 'cannot start' in message
    assert 'pip install -U maigret' in message


def test_the_error_points_a_distribution_build_at_its_package(monkeypatch):
    message = str(_reload_maigret(monkeypatch, 'curl_cffi'))

    assert 'distribution package' in message
    assert 'the package that provides it' in message


def test_a_nameless_import_error_still_says_something(monkeypatch):
    # Some ImportErrors carry no module name; the message must not read
    # "the Python module None is not installed".
    real_import = builtins.__import__

    def guarded(name, *args, **kwargs):
        if name == 'curl_cffi':
            raise ImportError('libcurl symbols missing')
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', guarded)
    saved = {name: mod for name, mod in sys.modules.items() if name == 'maigret' or name.startswith('maigret.')}
    for name in saved:
        del sys.modules[name]
    try:
        with pytest.raises(ImportError) as error:
            importlib.import_module('maigret')
    finally:
        sys.modules.update(saved)

    message = str(error.value)
    assert 'libcurl symbols missing' in message
    assert 'None' not in message.split('\n')[0]
