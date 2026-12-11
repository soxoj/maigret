import asyncio
import time
from typing import Any, Iterable, Callable


class AsyncioQueueGeneratorExecutor:
    def __init__(self, *args, **kwargs):
        self.workers_count = kwargs.get('in_parallel', 10)
        if self.workers_count <= 0:
            raise ValueError('Worker count must be greater than zero')
        self.queue: asyncio.Queue = asyncio.Queue()
        self.timeout = kwargs.get('timeout')
        self.logger = kwargs['logger']
        self._results: asyncio.Queue = asyncio.Queue()
        self._stop_signal = object()

    def _log_late_task_result(self, task):
        """Done-callback for a task we stopped waiting on (timed out or the
        worker itself was cancelled). Nothing else will ever retrieve this
        task's outcome, so without this callback asyncio logs a noisy
        "exception was never retrieved" once it finally finishes unwinding.
        """
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            self.logger.debug(f"Timed-out/cancelled check task raised: {exc}")

    def _check_outcome(self, query_task, kwargs):
        """Turn a finished check into the result it contributes.

        Whatever the check did to itself (raised, cancelled itself, or
        cancelled a task of its own and awaited it), this worker survives and
        reports the check's default, because one bad check must not stop the
        scan. Only the cancellation of the worker itself stops it, and that
        surfaces from the awaits in worker(), never from here.
        """
        try:
            return query_task.result()
        except asyncio.CancelledError:
            # CancelledError is a BaseException, so before this it walked
            # straight past worker()'s Exception handler, killed the worker
            # and silently dropped every query still queued behind it.
            self.logger.debug("Check was cancelled, using its default result")
            return kwargs.get('default')
        except BaseException as e:  # noqa: BLE001 - a check must not stop the scan
            self.logger.error(f"Error in worker: {e}", exc_info=True)
            return kwargs.get('default')

    async def worker(self):
        """Process tasks from the queue and put results into the results queue."""
        while True:
            task = await self.queue.get()
            if task is self._stop_signal:
                self.queue.task_done()
                break

            query_task = None
            kwargs = {}
            try:
                try:
                    f, args, kwargs = task
                    query_future = f(*args, **kwargs)
                    query_task = asyncio.create_task(query_future)

                    # Deliberately asyncio.wait(), not wait_for(): wait_for's
                    # cancel-on-timeout path awaits the cancelled task's own
                    # cleanup (e.g. closing an aiohttp/curl_cffi session)
                    # before returning. A site that holds its connection open
                    # without completing (bot protection doing exactly this)
                    # can make that cleanup itself take far longer than
                    # `timeout`, which blocks this worker — and the whole
                    # scan's progress — well past the configured timeout.
                    # asyncio.wait() returns the moment the deadline hits
                    # regardless of how long the task takes to actually
                    # unwind; we let that happen in the background instead of
                    # waiting on it here.
                    done, _ = await asyncio.wait(
                        {query_task}, timeout=self.timeout
                    )
                except asyncio.CancelledError:
                    # This worker itself was cancelled (Ctrl+C / Stop button —
                    # see run()'s finally). Its cancellation surfaces from the
                    # awaits above, while a check that cancels itself surfaces
                    # from query_task.result() in _check_outcome(), so the two
                    # are never confused: this branch re-raises so the worker
                    # stops, and it delivers no result for the query it was
                    # holding.
                    if query_task is not None and not query_task.done():
                        query_task.cancel()
                        query_task.add_done_callback(self._log_late_task_result)
                    raise
                except Exception as e:
                    self.logger.error(f"Error in worker: {e}", exc_info=True)
                    if 'default' in kwargs:
                        await self._results.put(kwargs['default'])
                    continue

                if query_task in done:
                    await self._results.put(self._check_outcome(query_task, kwargs))
                else:
                    query_task.cancel()
                    query_task.add_done_callback(self._log_late_task_result)
                    await self._results.put(kwargs.get('default'))
            finally:
                self.queue.task_done()

    async def run(self, queries: Iterable[Callable[..., Any]]):
        """Run workers to process queries in parallel."""
        start_time = time.time()

        # Add tasks to the queue
        for t in queries:
            await self.queue.put(t)

        # Create workers
        workers = [
            asyncio.create_task(self.worker()) for _ in range(self.workers_count)
        ]

        # Add stop signals
        for _ in range(self.workers_count):
            await self.queue.put(self._stop_signal)

        try:
            while any(w.done() is False for w in workers) or not self._results.empty():
                try:
                    result = await asyncio.wait_for(self._results.get(), timeout=1)
                    yield result
                except asyncio.TimeoutError:
                    pass
        finally:
            # If the consumer cancelled us (Ctrl+C → search_task.cancel()),
            # the workers are independent asyncio.Tasks that keep draining
            # the queue and blocking the finally — for ~timeout per item,
            # which is forever from the user's perspective. Cancel them
            # explicitly so this finally returns promptly. Swallow their
            # CancelledError via return_exceptions=True so it doesn't
            # re-raise here and mask the original cancellation.
            for w in workers:
                if not w.done():
                    w.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
            self.execution_time = time.time() - start_time
            self.logger.debug(f"Spent time: {self.execution_time}")
