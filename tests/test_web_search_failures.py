"""The web search flow reports failures and ignores repeated usernames."""

import asyncio

import pytest

from maigret.web import app as web_app


def test_parse_usernames_drops_repeats_but_keeps_order():
    form = {'usernames': 'alice, bob alice  carol,bob'}
    assert web_app.parse_usernames(form) == ['alice', 'bob', 'carol']


def test_all_searches_failing_raises(monkeypatch):
    async def failing_search(username, options, query_notify=None):
        raise RuntimeError('database not found')

    monkeypatch.setattr(web_app, 'maigret_search', failing_search)

    with pytest.raises(RuntimeError, match='database not found'):
        asyncio.run(web_app.search_multiple_usernames(['alice', 'bob'], {}))


def test_one_failing_search_keeps_the_others(monkeypatch):
    async def flaky_search(username, options, query_notify=None):
        if username == 'alice':
            raise RuntimeError('boom')
        return {'Site': {}}

    monkeypatch.setattr(web_app, 'maigret_search', flaky_search)

    results = asyncio.run(web_app.search_multiple_usernames(['alice', 'bob'], {}))
    assert results == [('bob', 'username', {'Site': {}})]


def test_failed_job_is_reported_as_failed(monkeypatch):
    async def failing_search(usernames, options):
        raise RuntimeError('database not found')

    monkeypatch.setattr(web_app, 'search_multiple_usernames', failing_search)
    web_app.background_jobs['t1'] = {'completed': False}
    try:
        web_app.process_search_task(['alice'], {}, 't1')
        assert web_app.job_results['t1']['status'] == 'failed'
        assert 'database not found' in web_app.job_results['t1']['error']
        assert web_app.background_jobs['t1']['completed']
    finally:
        web_app.background_jobs.pop('t1', None)
        web_app.job_results.pop('t1', None)
