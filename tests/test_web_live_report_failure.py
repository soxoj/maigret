"""A live scan whose report build fails must say so in the browser.

The live page tells the user "Completed — nothing to analyze" when the done
event carries no redirect. Report generation failing produced exactly that,
with the real error only in the server log, so a scan that found accounts
reported that there was nothing to analyze.
"""

import queue

import maigret.web.app as webapp


def _run(monkeypatch, results):
    async def fake_stream(job, usernames, options):
        return results

    def failing_reports(general_results, usernames, session_key, proxy=None):
        raise OSError("No space left on device")

    monkeypatch.setattr(webapp, '_stream_search', fake_stream)
    monkeypatch.setattr(webapp, 'build_reports', failing_reports)

    job_id = 'livefailure'
    webapp.live_jobs[job_id] = {
        'queue': queue.Queue(),
        'cancelled': False,
        'loop': None,
        'task': None,
    }
    webapp.run_stream_job(job_id, ['someone'], {'parsing': False})
    return webapp.live_jobs[job_id]


def _drain(job):
    events = []
    while not job['queue'].empty():
        events.append(job['queue'].get_nowait())
    return events


def test_failed_report_build_is_reported_to_the_browser(monkeypatch):
    job = _run(monkeypatch, [('someone', 'username', {'GitHub': {'status': None}})])

    events = _drain(job)
    done = [e for e in events if e.get('type') == 'done']
    assert done, events
    assert done[-1].get('error') == 'No space left on device'
    assert 'redirect' not in done[-1]
    webapp.live_jobs.clear()


def test_successful_report_build_carries_no_error(monkeypatch):
    def working_reports(general_results, usernames, session_key, proxy=None):
        return {
            'status': 'completed',
            'session_folder': f'search_{session_key}',
            'usernames': usernames,
        }

    async def fake_stream(job, usernames, options):
        return [('someone', 'username', {})]

    monkeypatch.setattr(webapp, '_stream_search', fake_stream)
    monkeypatch.setattr(webapp, 'build_reports', working_reports)

    job_id = 'liveok'
    webapp.live_jobs[job_id] = {
        'queue': queue.Queue(),
        'cancelled': False,
        'loop': None,
        'task': None,
    }
    webapp.run_stream_job(job_id, ['someone'], {'parsing': False})

    done = [e for e in _drain(webapp.live_jobs[job_id]) if e.get('type') == 'done'][-1]
    assert 'error' not in done
    assert done['redirect'] == '/results/search_liveok'
    webapp.live_jobs.clear()
