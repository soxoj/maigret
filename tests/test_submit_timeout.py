"""--submit must honour --timeout.

Submitter builds its own aiohttp session instead of going through
checking.py, and that session used to be created without a ClientTimeout. The
consequence is not a slow run, it is a hung one: `maigret --submit` waits on
the first unresponsive site forever, with no output and no way out except
Ctrl-C, and the --timeout the user passed is ignored on this path.
"""
import asyncio
import logging
import time
from types import SimpleNamespace

import pytest
from aiohttp import web

from maigret.submit import Submitter


def _submitter(timeout=7):
    args = SimpleNamespace(cookie_file="", proxy="", timeout=timeout)
    settings = SimpleNamespace(timeout=30)
    return Submitter(None, settings, logging.getLogger("test-submit"), args)


@pytest.mark.asyncio
async def test_submit_session_carries_the_requested_timeout():
    submitter = _submitter(7)
    try:
        assert submitter.session.timeout.total == 7
    finally:
        await submitter.close()


@pytest.mark.asyncio
async def test_submit_request_times_out_instead_of_hanging():
    async def never_answers(request):
        await asyncio.sleep(30)
        return web.Response(text="late")

    app = web.Application()
    app.router.add_get("/slow", never_answers)
    # shutdown_timeout keeps cleanup from waiting out the handler's own sleep.
    runner = web.AppRunner(app, shutdown_timeout=0.1)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = runner.addresses[0][1]

    submitter = _submitter(1)
    try:
        started = time.monotonic()
        with pytest.raises((asyncio.TimeoutError, TimeoutError)):
            await Submitter.get_html_response_to_compare(
                f"http://127.0.0.1:{port}/slow", session=submitter.session
            )
        # Without a session timeout this call returns after 30 seconds, or never.
        assert time.monotonic() - started < 10
    finally:
        await submitter.close()
        await runner.cleanup()
