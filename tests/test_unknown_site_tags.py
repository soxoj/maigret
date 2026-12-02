"""Unknown --site / --tags values should be named, with close-match hints."""

import logging

import pytest

from maigret.utils import close_name_matches


def test_close_name_matches_preserves_canonical_spelling():
    matches = close_name_matches("githb", ["GitHub", "GitLab", "BitBucket"])
    assert matches[0] == "GitHub"
    assert "GitHub" in matches
    assert close_name_matches("NoSuchSiteXYZ", ["GitHub", "GitLab"]) == []


@pytest.mark.asyncio
async def test_cli_names_unknown_site_and_suggests(tmp_path, monkeypatch, capsys):
    from maigret import maigret as cli

    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        [
            "maigret",
            "alice",
            "--site",
            "Githib",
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
    assert "Unknown site: Githib" in combined
    assert "Did you mean" in combined
    assert "GitHub" in combined
    assert "No sites to check, exiting!" in combined


@pytest.mark.asyncio
async def test_cli_names_unknown_tag_and_suggests(tmp_path, monkeypatch, capsys):
    from maigret import maigret as cli

    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        [
            "maigret",
            "alice",
            "--tags",
            "discusion",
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
    assert "Unknown tag: discusion" in combined
    assert "Did you mean" in combined
    # discussion is a real tag in the bundled DB
    assert "discussion" in combined.lower()
    assert "No sites to check, exiting!" in combined


@pytest.mark.asyncio
async def test_cli_warns_about_unknown_site_but_keeps_known_ones(
    tmp_path, monkeypatch, capsys
):
    from maigret import maigret as cli

    called = {}

    async def fake_maigret(*args, **kwargs):
        called["site_dict"] = kwargs.get("site_dict") or (args[1] if len(args) > 1 else {})
        return {}

    monkeypatch.setattr(cli, "maigret", fake_maigret)
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        [
            "maigret",
            "alice",
            "--site",
            "GitHub",
            "--site",
            "NoSuchSiteXYZ",
            "--no-color",
            "--no-autoupdate",
            "--no-progressbar",
        ],
    )

    await cli.main()

    captured = capsys.readouterr()
    combined = captured.out + captured.err
    assert "Unknown site: NoSuchSiteXYZ" in combined
    assert "No sites to check, exiting!" not in combined
    assert called.get("site_dict")
    assert any(name.lower() == "github" for name in called["site_dict"])
    assert "NoSuchSiteXYZ" not in called["site_dict"]
