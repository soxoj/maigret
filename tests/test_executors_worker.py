"""AsyncioQueueGeneratorExecutor worker behavior."""

import asyncio
import logging

import pytest

from maigret.executors import AsyncioQueueGeneratorExecutor


def _executor(timeout=1, in_parallel=2):
    return AsyncioQueueGeneratorExecutor(
        in_parallel=in_parallel, timeout=timeout, logger=logging.getLogger("exec-test")
    )


@pytest.mark.asyncio
async def test_results_come_back_for_every_query():
    async def job(value):
        return value * 2

    ex = _executor()
    results = []
    async for result in ex.run([(job, (i,), {}) for i in range(5)]):
        results.append(result)
    assert sorted(results) == [0, 2, 4, 6, 8]


@pytest.mark.asyncio
async def test_slow_query_falls_back_to_its_default():
    async def slow(default=None):
        await asyncio.sleep(10)

    async def fast():
        return "fast"

    ex = _executor(timeout=0.05)
    results = []
    async for result in ex.run(
        [
            (slow, (), {"default": "timed-out"}),
            (fast, (), {}),
        ]
    ):
        results.append(result)
    assert sorted(results) == ["fast", "timed-out"]


@pytest.mark.asyncio
async def test_failing_query_with_default_yields_the_default(caplog):
    async def boom(default=None):
        raise RuntimeError("explode")

    ex = _executor()
    with caplog.at_level(logging.ERROR, logger="exec-test"):
        async for result in ex.run([(boom, (), {"default": "fallback"})]):
            assert result == "fallback"
    assert "explode" in caplog.text


@pytest.mark.asyncio
async def test_late_task_exception_is_retrieved_and_logged():
    """A timed-out task that later raises must not log 'never retrieved'."""
    late_errors = []

    class SpyHandler(logging.Handler):
        def emit(self, record):
            late_errors.append(record.getMessage())

    logger = logging.getLogger("exec-late-test")
    spy = SpyHandler()
    logger.addHandler(spy)
    logger.setLevel(logging.DEBUG)

    async def stubborn(default=None):
        # Times out, gets cancelled, and turns the cancellation into a real
        # error while unwinding: the done-callback must retrieve and log it.
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            raise ValueError("late failure")

    ex = AsyncioQueueGeneratorExecutor(in_parallel=1, timeout=0.05, logger=logger)
    async for _ in ex.run([(stubborn, (), {"default": None})]):
        pass
    # let the cancelled task unwind
    await asyncio.sleep(0.2)
    assert any("late failure" in m for m in late_errors), late_errors
    logger.removeHandler(spy)


@pytest.mark.asyncio
async def test_cancelled_late_task_is_not_logged():
    logger = logging.getLogger("exec-cancel-test")
    messages = []

    class SpyHandler(logging.Handler):
        def emit(self, record):
            messages.append(record.getMessage())

    spy = SpyHandler()
    logger.addHandler(spy)
    logger.setLevel(logging.DEBUG)

    async def slow(default=None):
        await asyncio.sleep(10)

    ex = AsyncioQueueGeneratorExecutor(in_parallel=1, timeout=0.05, logger=logger)
    async for _ in ex.run([(slow, (), {"default": None})]):
        pass
    await asyncio.sleep(0.1)
    assert not any("Timed-out/cancelled" in m for m in messages), messages
    logger.removeHandler(SpyHandler)


def test_execution_time_is_recorded():
    async def job():
        return 1

    async def main():
        ex = _executor()
        async for _ in ex.run([(job, (), {})]):
            pass
        return ex

    ex = asyncio.run(main())
    assert ex.execution_time >= 0
