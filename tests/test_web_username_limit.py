"""The web UI must not start an unbounded number of scans from one request.

Each username in a search is a full scan of the site database plus four report
files on disk. Neither /search, /live nor /api/scan bounded the list, so a
single POST with a few thousand names started a few thousand scans, filled the
reports directory and kept the process busy long after the browser was gone.
The limit is now refused up front: a 400 for the JSON endpoint, a flash and a
redirect for the forms.
"""
import os

import pytest

from maigret.web import app as web_app_module

CUR_PATH = os.path.dirname(os.path.realpath(__file__))
TEST_DB = os.path.join(CUR_PATH, 'db.json')


@pytest.fixture
def web_app(tmp_path):
    web_app_module.app.config['TESTING'] = True
    web_app_module.app.config['REPORTS_FOLDER'] = str(tmp_path)
    web_app_module.app.config['MAIGRET_DB_FILE'] = TEST_DB
    web_app_module.app.config['SETTINGS_FILE'] = str(tmp_path / 'web_settings.json')
    web_app_module.background_jobs.clear()
    web_app_module.job_results.clear()
    web_app_module.live_jobs.clear()

    yield web_app_module

    web_app_module.background_jobs.clear()
    web_app_module.job_results.clear()
    web_app_module.live_jobs.clear()


def _names(count):
    return ' '.join(f'user{i}' for i in range(count))


@pytest.fixture
def client(web_app):
    c = web_app.app.test_client()
    with c.session_transaction() as sess:
        sess['csrf_token'] = 'test-token'
    c.environ_base['HTTP_X_CSRF_TOKEN'] = 'test-token'
    return c


def test_scan_endpoint_refuses_too_many_usernames(client, monkeypatch):
    started = []
    monkeypatch.setattr(
        web_app_module,
        'start_live_job',
        lambda usernames, options: started.append(usernames) or 'job-1',
    )
    limit = web_app_module.MAX_USERNAMES_PER_REQUEST

    resp = client.post('/api/scan', data={'usernames': _names(limit + 1)})

    assert resp.status_code == 400
    assert 'Too many usernames' in resp.get_json()['error']
    assert started == []


def test_scan_endpoint_accepts_exactly_the_limit(client, monkeypatch):
    started = []
    monkeypatch.setattr(
        web_app_module,
        'start_live_job',
        lambda usernames, options: started.append(usernames) or 'job-1',
    )
    limit = web_app_module.MAX_USERNAMES_PER_REQUEST

    resp = client.post('/api/scan', data={'usernames': _names(limit)})

    assert resp.status_code == 200
    assert resp.get_json()['job_id'] == 'job-1'
    assert len(started[0]) == limit


def test_search_form_refuses_too_many_usernames(client):
    limit = web_app_module.MAX_USERNAMES_PER_REQUEST
    before = len(web_app_module.background_jobs)

    resp = client.post(
        '/search', data={'usernames': _names(limit + 1)}, follow_redirects=True
    )

    assert resp.status_code == 200
    assert 'Too many usernames' in resp.get_data(as_text=True)
    assert len(web_app_module.background_jobs) == before


def test_live_form_refuses_too_many_usernames(client):
    limit = web_app_module.MAX_USERNAMES_PER_REQUEST
    before = len(web_app_module.live_jobs)

    resp = client.post(
        '/live', data={'usernames': _names(limit + 1)}, follow_redirects=True
    )

    assert resp.status_code == 200
    assert 'Too many usernames' in resp.get_data(as_text=True)
    assert len(web_app_module.live_jobs) == before
