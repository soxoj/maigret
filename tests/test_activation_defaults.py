"""Activator functions must not use mutable default arguments."""

import inspect

from maigret.activation import ParsingActivator


def _activators():
    return [
        (name, fn)
        for name, fn in vars(ParsingActivator).items()
        if callable(fn) and not name.startswith("_")
    ]


def test_no_mutable_defaults():
    for name, fn in _activators():
        for param in inspect.signature(fn).parameters.values():
            assert not isinstance(param.default, (dict, list, set)), (
                f"{name} has mutable default {param.default!r}"
            )


def test_activators_exist():
    names = [name for name, _ in _activators()]
    assert "twitter" in names and "vimeo" in names
