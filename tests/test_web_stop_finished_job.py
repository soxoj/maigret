"""Stopping a scan that has already finished must not answer 500.

The live-scan worker closes its event loop as soon as the last check returns
and builds the reports afterwards, so the job sits in ``live_jobs`` with a
closed loop and a finished task for the whole report-building phase. A Stop
click in that window used to reach ``loop.call_soon_threadsafe`` and come back
as ``RuntimeError: Event loop is closed``.
"""

import asyncio
import queue

import pytest

import maigret.web.app as webapp


@pytest.fixture()
def client():
    webapp.app.config.update(TESTING=False)
    c = webapp.app.test_client()
    with c.session_transaction() as sess:
        sess['csrf_token'] = 'test-token'
    yield c
    webapp.live_jobs.clear()


def _finished_job(job_id):
    loop = asyncio.new_event_loop()
    task = loop.create_task(asyncio.sleep(0))
    loop.run_until_complete(task)
    loop.close()
    webapp.live_jobs[job_id] = {
        'queue': queue.Queue(),
        'cancelled': False,
        'loop': loop,
        'task': task,
    }
    return task


def test_stop_after_the_worker_closed_its_loop(client):
    task = _finished_job('justfinished')

    response = client.post('/api/scan/justfinished/stop', data={'csrf_token': 'test-token'})

    assert response.status_code == 200
    assert response.get_json() == {'ok': True}
    assert task.done()


def test_stop_still_cancels_a_running_check(client):
    cancelled = []

    class FakeTask:
        def done(self):
            return False

        def cancel(self):
            cancelled.append(True)

    class FakeLoop:
        def call_soon_threadsafe(self, fn):
            fn()

    webapp.live_jobs['running'] = {
        'queue': queue.Queue(),
        'cancelled': False,
        'loop': FakeLoop(),
        'task': FakeTask(),
    }

    response = client.post('/api/scan/running/stop', data={'csrf_token': 'test-token'})

    assert response.status_code == 200
    assert cancelled == [True]
    assert webapp.live_jobs['running']['cancelled'] is True
