"""Report file names must stay distinct for distinct usernames.

Two usernames that differ only in a character a file system forbids used to
sanitize to the same file name, so the second report silently overwrote the
first.
"""

import logging
import sys
from unittest import mock

import pytest

from maigret import maigret as maigret_module
from maigret.utils import report_filename_part


@pytest.fixture
def restore_maigret_log_level():
    # main() sets the level of the maigret logger; leave it as found for the tests that run after
    logger = logging.getLogger('maigret')
    level = logger.level
    yield
    logger.setLevel(level)


@pytest.mark.parametrize(
    'first, second',
    [
        ('a:b', 'a_b'),
        ('a*b', 'a_b'),
        ('a?b', 'a_b'),
        ('a/b', 'a_b'),
        ('a\\b', 'a_b'),
        ('a"b', 'a_b'),
    ],
)
def test_sanitized_names_stay_distinct(first, second):
    assert report_filename_part(first) != report_filename_part(second)


def test_plain_username_keeps_its_name():
    assert report_filename_part('alice') == 'alice'
    assert report_filename_part('alice.42') == 'alice.42'
    assert report_filename_part('alice-42_x') == 'alice-42_x'


def test_sanitized_name_is_filesystem_safe():
    for username in ('a:b', 'a/b', 'a\\b', 'a\x01b', 'a<b>c'):
        name = report_filename_part(username)
        assert not any(c in name for c in '\\/:*?"<>|')
        assert name.strip() == name


@pytest.mark.asyncio
async def test_two_usernames_write_two_reports(tmp_path, monkeypatch, restore_maigret_log_level):
    """End to end: both usernames keep a report of their own."""
    calls = []

    async def fake_search(**kwargs):
        calls.append(kwargs['username'])
        return {}

    monkeypatch.chdir(tmp_path)
    with mock.patch.object(
        sys, 'argv', ['maigret', '--no-autoupdate', '--no-progressbar', '--csv',
                      '-fo', '.', 'a:b', 'a_b']
    ), mock.patch.object(maigret_module, 'maigret', fake_search):
        try:
            await maigret_module.main()
        except SystemExit:
            pass

    reports = sorted(p.name for p in tmp_path.glob('report_*.csv'))
    assert calls == ['a:b', 'a_b']
    assert len(reports) == 2, reports
