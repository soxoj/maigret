"""Importing maigret must leave the host application's event loop policy alone."""

import subprocess
import sys

SCRIPT = """
import asyncio
before = type(asyncio.get_event_loop_policy())
import maigret
assert type(asyncio.get_event_loop_policy()) is before
"""


def test_import_keeps_event_loop_policy():
    subprocess.run([sys.executable, '-W', 'ignore', '-c', SCRIPT], check=True)
