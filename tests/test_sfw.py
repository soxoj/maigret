"""--sfw skips adult sites and keeps whatever --exclude-tags already says."""

import importlib
import json
import logging
import signal
import sys
from unittest.mock import AsyncMock, Mock

import pytest

from maigret.settings import SETTINGS_FILES_PATHS, Settings

module = importlib.import_module('maigret.maigret')


def _site(tags):
    return {
        'url': 'http://127.0.0.1/users/{username}',
        'urlMain': 'http://127.0.0.1',
        'checkType': 'status_code',
        'tags': tags,
    }


@pytest.fixture
def run(tmp_path, monkeypatch):
    db = tmp_path / 'data.json'
    db.write_text(
        json.dumps(
            {
                'sites': {
                    'Plain': _site(['forum']),
                    'Adult': _site(['porn']),
                    'Erotica': _site(['erotic']),
                    'Dating': _site(['dating']),
                },
                'engines': {},
                'tags': [],
            }
        )
    )
    real_load = Settings.load
    monkeypatch.setattr(
        Settings, 'load', lambda self: real_load(self, SETTINGS_FILES_PATHS[:1])
    )
    monkeypatch.setattr(module, 'load_activation_cache', Mock(return_value={}))
    monkeypatch.setattr(module, 'save_activation_cache', Mock())
    monkeypatch.setattr(module, 'get_plaintext_report', Mock(return_value=''))
    monkeypatch.setattr(
        module, 'generate_report_context', Mock(return_value={'username': 'alice'})
    )
    search = AsyncMock(return_value={})
    monkeypatch.setattr(module, 'maigret', search)
    handler = signal.getsignal(signal.SIGINT)
    logger = logging.getLogger('maigret')
    level = logger.level

    async def go(*args):
        monkeypatch.setattr(
            sys,
            'argv',
            ['maigret', '--no-autoupdate', '--no-color', '--no-progressbar',
             '--db', str(db), '-fo', str(tmp_path), 'alice', *args],
        )
        await module.main()
        return sorted(search.call_args.kwargs['site_dict'])

    yield go
    signal.signal(signal.SIGINT, handler)
    logger.setLevel(level)


async def test_default_search_includes_adult_sites(run):
    assert await run() == ['Adult', 'Dating', 'Erotica', 'Plain']


async def test_sfw_skips_porn_and_erotic_sites(run):
    assert await run('--sfw') == ['Dating', 'Plain']


async def test_sfw_keeps_explicit_exclude_tags(run):
    assert await run('--sfw', '--exclude-tags', 'dating') == ['Plain']
