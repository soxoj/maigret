"""Version strings with a suffix must not collapse to (0, 0, 0).

_parse_version is used to compare the running Maigret against the
min_maigret_version a downloaded site database requires. It split on dots and
ran int() over every part, so any PEP 440 suffix (0.6.7rc1, 0.6.7.dev3,
0.6.7.post1), a leading "v", or a distribution revision (0.6.7-1) made the
whole string unparseable and it fell back to (0, 0, 0). A dev or distribution
build then compared as older than every database, and the updater refused a
database it can actually run, telling the user to upgrade a version that is
current.
"""
import pytest

from maigret.db_updater import _is_version_compatible, _parse_version


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("0.6.7", (0, 6, 7)),
        ("v0.6.7", (0, 6, 7)),
        ("0.6.7.dev3", (0, 6, 7)),
        ("0.6.7rc1", (0, 6, 7)),
        ("0.6.7.post1", (0, 6, 7)),
        ("0.6.7-1", (0, 6, 7)),
        ("0.6", (0, 6, 0)),
        ("1", (1, 0, 0)),
        ("  0.6.7  ", (0, 6, 7)),
        ("bad", (0, 0, 0)),
        ("", (0, 0, 0)),
    ],
)
def test_parse_version_keeps_the_release_segment(raw, expected):
    assert _parse_version(raw) == expected


def test_suffixed_build_is_compatible_with_its_own_release(monkeypatch):
    monkeypatch.setattr("maigret.db_updater.__version__", "0.6.7.dev3")
    assert _is_version_compatible({"min_maigret_version": "0.6.7"}) is True


def test_suffixed_minimum_version_is_honoured(monkeypatch):
    monkeypatch.setattr("maigret.db_updater.__version__", "0.6.7")
    assert _is_version_compatible({"min_maigret_version": "0.7.0rc1"}) is False
