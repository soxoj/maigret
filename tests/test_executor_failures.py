import asyncio
import logging
from typing import Any, cast
from unittest.mock import patch

import pytest

from maigret.checking import SimpleAiohttpChecker, maigret
from maigret.notify import QueryNotifyPrint
from maigret.executors import AsyncioQueueGeneratorExecutor
from maigret.result import MaigretCheckStatus
from maigret.sites import MaigretSite


async def fail_query(**kwargs):
    raise OSError(24, 'Too many open files')


async def pass_query(**kwargs):
    return 'completed'


@pytest.mark.asyncio
async def test_failed_query_yields_default_and_worker_continues():
    executor = AsyncioQueueGeneratorExecutor(
        logger=logging.getLogger(__name__), in_parallel=1
    )
    queries: list[tuple] = [
        (fail_query, [], {'default': 'failed'}),
        (pass_query, [], {}),
    ]

    results = [result async for result in executor.run(cast(Any, queries))]

    assert results == ['failed', 'completed']
    assert executor.queue.empty()


@pytest.mark.asyncio
async def test_cancelled_query_does_not_yield_failure_default():
    started = asyncio.Event()

    async def wait_for_cancellation(**kwargs):
        started.set()
        await asyncio.Event().wait()

    executor = AsyncioQueueGeneratorExecutor(
        logger=logging.getLogger(__name__), in_parallel=1
    )
    results = []

    async def consume():
        async for result in executor.run(
            cast(Any, [(wait_for_cancellation, [], {'default': 'should-not-appear'})])
        ):
            results.append(result)

    consumer = asyncio.create_task(consume())
    await started.wait()
    consumer.cancel()
    with pytest.raises(asyncio.CancelledError):
        await consumer
    assert results == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'failure_stage, recovers', [('check', False), ('check', True), ('connector', False)]
)
async def test_checker_exception_retains_site_and_allows_retry(failure_stage, recovers):
    site = MaigretSite(
        'Example',
        {
            'urlMain': 'https://example.test',
            'url': 'https://example.test/{username}',
            'checkType': 'status_code',
        },
    )
    logger = logging.getLogger(__name__)
    side_effect = [
        OSError(24, 'Too many open files'),
        ('profile', 200, None) if recovers else OSError(24, 'Too many open files'),
    ]
    if failure_stage == 'connector':
        mocked_call = patch('maigret.checking.TCPConnector', side_effect=side_effect)
    else:
        mocked_call = patch.object(
            SimpleAiohttpChecker, 'check', side_effect=side_effect
        )
    with mocked_call as check:
        result = await maigret(
            'alice',
            {'Example': site},
            logger,
            retries=1,
            no_progressbar=True,
            timeout=0.1,
        )

    assert check.call_count == 2
    assert set(result) == {'Example'}
    expected = MaigretCheckStatus.CLAIMED if recovers else MaigretCheckStatus.UNKNOWN
    assert result['Example']['status'].status == expected
    if not recovers:
        assert result['Example']['status'].error.type == 'Request failed'


@pytest.mark.asyncio
@pytest.mark.parametrize('has_default', [False, True])
@pytest.mark.parametrize('default', [None, 'fallback'])
async def test_synchronous_failure_respects_optional_default(has_default, default):
    def fail_before_await(**kwargs):
        raise ValueError('invalid query setup')

    executor = AsyncioQueueGeneratorExecutor(
        logger=logging.getLogger(__name__), in_parallel=1
    )
    options = {'default': default} if has_default else {}
    results = [
        result
        async for result in executor.run(cast(Any, [(fail_before_await, [], options)]))
    ]
    assert results == ([default] if has_default else [])


@pytest.mark.asyncio
async def test_malformed_task_does_not_reuse_previous_default():
    executor = AsyncioQueueGeneratorExecutor(
        logger=logging.getLogger(__name__), in_parallel=1
    )
    queries: list[tuple] = [
        (fail_query, [], {'default': 'first-failure'}),
        ('malformed',),
        (pass_query, [], {}),
    ]

    results = [result async for result in executor.run(cast(Any, queries))]

    assert results == ['first-failure', 'completed']
    assert executor.queue.empty()


async def cancel_itself(**kwargs):
    raise asyncio.CancelledError()


async def cancel_from_inner_task(**kwargs):
    """Cancels a child task and awaits it, so the CancelledError surfaces
    inside the check itself - the way it does when a library a check uses
    cancels one of its own tasks."""
    child = asyncio.create_task(asyncio.Event().wait())
    await asyncio.sleep(0)
    child.cancel()
    await child
    return 'unreachable'


class CheckAborted(BaseException):
    """A BaseException that is not a cancellation, as a check library's own
    abort type could be."""


async def abort_query(**kwargs):
    raise CheckAborted('check aborted')


async def pass_default(**kwargs):
    return kwargs.get('default')


@pytest.mark.asyncio
async def test_check_cancelling_itself_does_not_kill_the_worker_pool():
    executor = AsyncioQueueGeneratorExecutor(
        logger=logging.getLogger(__name__), in_parallel=1
    )
    queries: list[tuple] = [
        (cancel_itself, [], {'default': 'cancelled'}),
        (pass_query, [], {'default': 'completed'}),
    ]

    results = [result async for result in executor.run(cast(Any, queries))]

    assert results == ['cancelled', 'completed']
    assert executor.queue.empty()


@pytest.mark.asyncio
async def test_check_cancelled_from_inside_does_not_drop_queued_queries():
    executor = AsyncioQueueGeneratorExecutor(
        logger=logging.getLogger(__name__), in_parallel=3
    )
    queries: list[tuple] = [
        (pass_default, [], {'default': 'first'}),
        (cancel_from_inner_task, [], {'default': 'second'}),
        (pass_default, [], {'default': 'third'}),
    ]

    results = [result async for result in executor.run(cast(Any, queries))]

    assert sorted(results) == ['first', 'second', 'third']


@pytest.mark.asyncio
async def test_check_raising_base_exception_does_not_kill_the_worker_pool():
    executor = AsyncioQueueGeneratorExecutor(
        logger=logging.getLogger(__name__), in_parallel=1
    )
    queries: list[tuple] = [
        (abort_query, [], {'default': 'aborted'}),
        (pass_default, [], {'default': 'completed'}),
    ]

    results = [result async for result in executor.run(cast(Any, queries))]

    assert results == ['aborted', 'completed']


@pytest.mark.asyncio
async def test_worker_cancelled_while_a_check_runs_stops_and_delivers_nothing():
    """The worker's own cancellation must still stop it and stay a
    CancelledError: it must not be mistaken for a self-cancelled check and
    turned into a default result, which would leave the pool running."""
    started = asyncio.Event()
    unwound = asyncio.Event()

    async def blocking_check(**kwargs):
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            unwound.set()

    executor = AsyncioQueueGeneratorExecutor(
        logger=logging.getLogger(__name__), in_parallel=1
    )
    await executor.queue.put((blocking_check, [], {'default': 'should-not-appear'}))
    worker = asyncio.create_task(executor.worker())
    await started.wait()

    worker.cancel()
    with pytest.raises(asyncio.CancelledError):
        await worker

    assert worker.cancelled()
    assert executor._results.empty()
    # the in-flight check was cancelled rather than left running
    await asyncio.wait_for(unwound.wait(), timeout=1)


@pytest.mark.asyncio
async def test_cancelled_check_does_not_truncate_the_scan():
    sites = {
        name: MaigretSite(
            name,
            {
                'urlMain': f'https://{name.lower()}.test',
                'url': f'https://{name.lower()}.test/{{username}}',
                'checkType': 'status_code',
            },
        )
        for name in ('Alpha', 'Beta', 'Gamma')
    }
    checked = []

    def side_effect(*args, **kwargs):
        checked.append(1)
        if len(checked) == 1:
            raise asyncio.CancelledError()
        return ('profile', 200, None)

    with patch.object(SimpleAiohttpChecker, 'check', side_effect=side_effect):
        results = await maigret(
            'alice',
            sites,
            logging.getLogger(__name__),
            query_notify=QueryNotifyPrint(silent=True),
            retries=0,
            no_progressbar=True,
            timeout=0.5,
            max_connections=1,
        )

    assert set(results) == {'Alpha', 'Beta', 'Gamma'}
    assert len(checked) == 3
    assert results['Alpha']['status'].status == MaigretCheckStatus.UNKNOWN
    assert results['Beta']['status'].status == MaigretCheckStatus.CLAIMED
    assert results['Gamma']['status'].status == MaigretCheckStatus.CLAIMED
