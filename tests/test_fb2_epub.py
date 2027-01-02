"""fb2-epub.com answers HTTP 200 for usernames that do not exist (issue #4121).

A status_code check therefore claims every name. The entry has to require
something that only a real profile page carries. The pages here are
synthetic: they test the check logic, not the live site.
"""

import logging
import os
from unittest.mock import Mock

import pytest

from maigret.checking import process_site_result
from maigret.result import MaigretCheckStatus
from maigret.sites import MaigretDatabase

DATA = os.path.join(
    os.path.dirname(__file__), '..', 'maigret', 'resources', 'data.json'
)

# Any DLE page carries the generator tag, whether or not the user exists.
MISSING_USER_PAGE = (
    '<html><head><meta name="generator" content="DataLife Engine">'
    '<title>fb2-epub.com</title></head><body></body></html>'
)


@pytest.fixture(scope='module')
def site():
    return MaigretDatabase().load_from_path(DATA).sites_dict['fb2-epub.com']


def _check(site, html, status_code=200):
    info = {
        'username': 'someuser',
        'parsing_enabled': False,
        'url_user': 'https://fb2-epub.com/index.php?subaction=userinfo&user=someuser',
    }
    result = process_site_result(
        (html, status_code, None), Mock(), logging.getLogger(__name__), info, site
    )
    return result['status'].status


def test_fb2_epub_does_not_rely_on_status_code(site):
    assert site.check_type == 'message'
    assert site.presense_strs
    assert 'DataLife Engine' not in site.presense_strs


def test_fb2_epub_missing_user_with_http_200_is_not_claimed(site):
    assert _check(site, MISSING_USER_PAGE) != MaigretCheckStatus.CLAIMED


def test_fb2_epub_profile_marker_is_claimed(site):
    assert site.presense_strs, 'no profile marker set'
    page = MISSING_USER_PAGE.replace('<body>', '<body>' + site.presense_strs[0])
    assert _check(site, page) == MaigretCheckStatus.CLAIMED


def test_fb2_epub_missing_user_text_is_not_claimed(site):
    assert site.absence_strs, 'no absence marker set'
    page = MISSING_USER_PAGE.replace('<body>', '<body>' + site.absence_strs[0])
    assert _check(site, page) != MaigretCheckStatus.CLAIMED


def test_fb2_epub_bot_check_page_is_unknown_not_claimed(site):
    # The AEGIS ANTIBOT wall answers HTTP 200 before any profile is served.
    page = MISSING_USER_PAGE.replace(
        '<body>', '<body><form><input type="hidden" name="aw_token" value="x"></form>'
    )
    assert _check(site, page) == MaigretCheckStatus.UNKNOWN
