"""A broken --db file must name the path and the parse error, not fall back silently."""

import logging
import os

import pytest


@pytest.mark.asyncio
async def test_cli_reports_malformed_custom_db_and_exits(tmp_path, monkeypatch, capsys):
    from maigret import maigret as cli

    bad_db = tmp_path / "bad.json"
    bad_db.write_text("{bad", encoding="utf-8")

    def unexpected_search(*args, **kwargs):
        pytest.fail("malformed --db reached a site search")

    monkeypatch.setattr(cli, "maigret", unexpected_search)
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        [
            "maigret",
            "alice",
            "--db",
            str(bad_db),
            "--site",
            "GitHub",
            "--no-color",
            "--no-autoupdate",
            "--no-progressbar",
        ],
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 2
    captured = capsys.readouterr()
    combined = captured.out + captured.err
    assert "Falling back to bundled database" not in combined
    assert "Using sites database:" not in combined
    assert "Custom database could not be loaded" in combined
    assert str(bad_db) in combined
    assert "Expecting" in combined or "JSON" in combined or "json" in combined


@pytest.mark.skipif(
    not hasattr(os, "geteuid") or os.geteuid() == 0,
    reason="needs POSIX permissions, and root can read anyway",
)
@pytest.mark.asyncio
async def test_cli_reports_unreadable_custom_db_and_exits(tmp_path, monkeypatch, capsys):
    from maigret import maigret as cli

    bad_db = tmp_path / "unreadable.json"
    bad_db.write_text('{"sites": {}, "engines": {}, "tags": []}', encoding="utf-8")
    os.chmod(bad_db, 0)

    def unexpected_search(*args, **kwargs):
        pytest.fail("unreadable --db reached a site search")

    monkeypatch.setattr(cli, "maigret", unexpected_search)
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        [
            "maigret",
            "alice",
            "--db",
            str(bad_db),
            "--site",
            "GitHub",
            "--no-color",
            "--no-autoupdate",
            "--no-progressbar",
        ],
    )

    try:
        with pytest.raises(SystemExit) as exc:
            await cli.main()
    finally:
        os.chmod(bad_db, 0o644)

    assert exc.value.code == 2
    captured = capsys.readouterr()
    combined = captured.out + captured.err
    assert "Falling back to bundled database" not in combined
    assert "Custom database could not be loaded" in combined
    assert str(bad_db) in combined


@pytest.mark.asyncio
async def test_cli_falls_back_when_autoupdate_cache_has_broken_schema(
    tmp_path, monkeypatch, capsys
):
    """A cached DB that parses as JSON but fails schema must not be treated as --db."""
    from maigret import db_updater
    from maigret import maigret as cli

    cache = tmp_path / "cached-data.json"
    # Valid JSON with a sites key (so _best_local would accept it), but the
    # entry is not a site object, so load_from_json raises.
    cache.write_text(
        '{"sites": {"Broken": "not-a-site-object"}, "engines": {}, "tags": []}',
        encoding="utf-8",
    )

    def resolve_to_cache(*args, **kwargs):
        return str(cache)

    called = {}

    async def fake_search(*args, **kwargs):
        called["ran"] = True
        return {}

    monkeypatch.setattr(db_updater, "resolve_db_path", resolve_to_cache)
    monkeypatch.setattr(cli, "maigret", fake_search)
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        [
            "maigret",
            "alice",
            "--site",
            "GitHub",
            "--no-color",
            "--no-autoupdate",
            "--no-progressbar",
        ],
    )

    await cli.main()

    captured = capsys.readouterr()
    combined = captured.out + captured.err
    assert "Custom database could not be loaded" not in combined
    assert "Falling back to bundled database" in combined
    assert "Using sites database:" in combined
    assert called.get("ran") is True
