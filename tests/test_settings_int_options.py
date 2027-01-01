"""Integer settings from settings.json must be validated without TypeError tracebacks."""

import json
import logging
import os
import subprocess
import sys

import pytest


async def _run_cli(monkeypatch, tmp_path, attr, value, extra_argv=()):
    from maigret import db_updater
    from maigret import maigret as cli

    reached = []

    def stop_at_db(*args, **kwargs):
        reached.append(True)
        raise RuntimeError("stop after argument checks")

    monkeypatch.setattr(db_updater, "resolve_db_path", stop_at_db)
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    original_load = cli.Settings.load

    def load(settings):
        result = original_load(settings)
        setattr(settings, attr, value)
        return result

    monkeypatch.setattr(cli.Settings, "load", load)
    monkeypatch.setattr("sys.argv", ["maigret", "alice", "--no-color", *extra_argv])
    return cli, reached


@pytest.mark.parametrize(
    "attr, value, expected_fragment",
    [
        ("retries_count", None, "--retries must be an integer"),
        ("retries_count", 1.5, "--retries must be an integer"),
        ("retries_count", True, "--retries must be an integer"),
        ("retries_count", -1, "--retries must be zero or greater"),
        ("max_connections", None, "--max-connections must be an integer"),
        ("max_connections", 2.5, "--max-connections must be an integer"),
        ("max_connections", False, "--max-connections must be an integer"),
        ("max_connections", 0, "--max-connections must be greater than zero"),
        ("top_sites_count", None, "--top-sites must be an integer"),
        ("top_sites_count", 10.5, "--top-sites must be an integer"),
        ("top_sites_count", True, "--top-sites must be an integer"),
        ("top_sites_count", -5, "--top-sites must be zero or greater"),
    ],
)
@pytest.mark.asyncio
async def test_cli_rejects_invalid_integer_settings(
    attr, value, expected_fragment, tmp_path, monkeypatch, capsys
):
    cli, reached = await _run_cli(monkeypatch, tmp_path, attr, value)
    with pytest.raises(SystemExit) as exc:
        await cli.main()
    assert exc.value.code == 2
    assert expected_fragment in capsys.readouterr().err
    assert not reached


@pytest.mark.parametrize(
    "key, value, extra, expected",
    [
        ("retries_count", None, [], "--retries must be an integer"),
        ("max_connections", None, [], "--max-connections must be an integer"),
        ("top_sites_count", None, [], "--top-sites must be an integer"),
        ("web_interface_port", None, ["--web", "0"], "--web port must be an integer"),
        ("web_interface_port", 8080.5, ["--web", "0"], "--web port must be an integer"),
        ("web_interface_port", True, ["--web", "0"], "--web port must be an integer"),
    ],
)
def test_cli_subprocess_exits_2_without_traceback_for_bad_int_settings(
    tmp_path, key, value, extra, expected
):
    import maigret

    pkg_parent = os.path.dirname(os.path.dirname(os.path.abspath(maigret.__file__)))
    env = dict(os.environ, PYTHONPATH=pkg_parent)
    (tmp_path / "settings.json").write_text(json.dumps({key: value}), encoding="utf-8")
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "maigret",
            "alice",
            "--site",
            "GitHub",
            "--no-autoupdate",
            "--no-color",
            *extra,
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert expected in proc.stderr
    assert "Traceback" not in proc.stderr
