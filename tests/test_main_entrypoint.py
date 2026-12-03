"""The package entry point runs the CLI."""

import subprocess
import sys


def test_python_m_maigret_help_exits_zero():
    result = subprocess.run(
        [sys.executable, "-m", "maigret", "--help"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0
    assert "usage:" in result.stdout.lower() or "Usage" in result.stdout
