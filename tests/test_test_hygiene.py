"""Guards on the test suite itself.

Two failure modes that silently erase coverage:
- a bare ``a == b`` expression statement in a test compares and throws the
  result away, so the test passes no matter what;
- a non-slow test opening a remote socket breaks the pytest.ini promise
  that ``-m 'not slow'`` runs offline.
"""

import ast
import socket
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent


def _bare_comparisons():
    offenders = []
    for path in sorted(TESTS_DIR.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                for stmt in ast.walk(node):
                    if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Compare):
                        offenders.append(f"{path.name}:{stmt.lineno} in {node.name}")
    return offenders


def test_no_bare_comparison_statements_in_tests():
    assert _bare_comparisons() == []


def test_fast_tests_run_with_guarded_sockets():
    # The autouse fixture in conftest.py swaps socket.socket.connect for a
    # localhost-only guard in tests not marked slow.
    assert "guarded_connect" in getattr(socket.socket.connect, "__qualname__", "")
