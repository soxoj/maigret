"""Guards on the test suite itself.

Two failure modes that silently erase coverage:
- a bare ``a == b`` expression statement in a test compares and throws the
  result away, so the test passes no matter what;
- a non-slow test opening a remote socket breaks the pytest.ini promise
  that ``-m 'not slow'`` runs offline.
"""

import socket
import pytest

def test_fast_tests_run_with_guarded_sockets():
    # The autouse fixture in conftest.py swaps socket.socket.connect for a
    # localhost-only guard in tests not marked slow.
    assert "guarded_connect" in getattr(socket.socket.connect, "__qualname__", "")
