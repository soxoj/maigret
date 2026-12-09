"""--self-check is a mode of its own: it validates the database and stops."""

import asyncio
import json
import logging
import sys
from unittest import mock

import pytest

from maigret import maigret as maigret_module


@pytest.fixture
def restore_maigret_log_level():
    logger = logging.getLogger('maigret')
    level = logger.level
    yield
    logger.setLevel(level)


def run_main():
    """Run the CLI's main() and return its exit code, or None if it returned."""
    try:
        return asyncio.run(maigret_module.main())
    except SystemExit as exit_info:
        return exit_info.code


def write_db(tmp_path):
    db = tmp_path / 'db.json'
    db.write_text(
        json.dumps(
            {
                'sites': {
                    'Example': {
                        'urlMain': 'https://example.test',
                        'url': 'https://example.test/{username}',
                        'checkType': 'status_code',
                    }
                }
            }
        )
    )
    return db


def test_self_check_mode_does_not_start_a_scan(tmp_path, restore_maigret_log_level):
    """A username next to --self-check used to start a full scan after the
    self-check: scan traffic and a report the user never asked for."""
    calls = []

    async def fake_self_check(*args, **kwargs):
        calls.append('self_check')
        return {'needs_update': False, 'results': [], 'total_issues': 0}

    async def fake_search(**kwargs):
        calls.append('search')
        return {}

    argv = [
        'maigret', '--no-autoupdate', '--no-progressbar',
        '--db', str(write_db(tmp_path)),
        '--folderoutput', str(tmp_path / 'out'),
        '--self-check', 'alice',
    ]
    with mock.patch.object(sys, 'argv', argv), mock.patch.object(
        maigret_module, 'self_check', fake_self_check
    ), mock.patch.object(maigret_module, 'maigret', fake_search):
        exit_code = run_main()

    assert calls == ['self_check']
    assert exit_code == 0


def test_self_check_mode_writes_no_reports(tmp_path, restore_maigret_log_level):
    async def fake_self_check(*args, **kwargs):
        return {'needs_update': False, 'results': [], 'total_issues': 0}

    out = tmp_path / 'out'
    argv = [
        'maigret', '--no-autoupdate', '--no-progressbar', '--csv',
        '--db', str(write_db(tmp_path)),
        '--folderoutput', str(out),
        '--self-check', 'alice',
    ]
    with mock.patch.object(sys, 'argv', argv), mock.patch.object(
        maigret_module, 'self_check', fake_self_check
    ):
        exit_code = run_main()

    assert exit_code == 0
    assert not out.exists() or not any(out.iterdir())
