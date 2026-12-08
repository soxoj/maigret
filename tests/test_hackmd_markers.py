"""HackMD profile titles use a fullwidth bar ("Name｜HackMD"); the 404 page keeps " - ".

The presence marker must match live profile titles and must not match the 404 page.
"""

import json
import os

DATA = os.path.join(os.path.dirname(__file__), '..', 'maigret', 'resources', 'data.json')


def _site():
    with open(DATA, encoding='utf-8') as f:
        return json.load(f)['sites']['Hack MD']


def test_hackmd_presence_marker_matches_profile_title():
    page = '<title>blue｜HackMD</title>'
    assert any(m in page for m in _site()['presenseStrs'])


def test_hackmd_presence_marker_ignores_404_page():
    page = '<title>404 Not Found - HackMD</title>'
    assert not any(m in page for m in _site()['presenseStrs'])
    assert any(m in page for m in _site()['absenceStrs'])
