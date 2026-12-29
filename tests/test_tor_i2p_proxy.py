"""A malformed --tor-proxy or --i2p-proxy must fail at startup.

Before this check, a typo such as --tor-proxy 127.0.0.1:9050 was only hit
inside each Tor/I2P worker: every such site printed a traceback, came back
as "Request failed", and the run still exited 0.
"""

import logging

import pytest

from maigret.utils import validate_proxy_url


@pytest.mark.parametrize(
    "option",
    ["--tor-proxy", "--i2p-proxy"],
)
@pytest.mark.parametrize(
    "proxy",
    [
        "127.0.0.1:9050",
        "socks5://127.0.0.1",
        "socks5://127.0.0.1:99999",
        "ftp://127.0.0.1:9050",
        "socks5://",
    ],
)
@pytest.mark.asyncio
async def test_cli_rejects_invalid_gateway_before_any_check(
    option, proxy, tmp_path, monkeypatch, capsys
):
    from maigret import db_updater
    from maigret import maigret as cli

    def unexpected_database_load(*args, **kwargs):
        pytest.fail(f"invalid {option} reached database resolution")

    monkeypatch.setattr(db_updater, "resolve_db_path", unexpected_database_load)
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        ["maigret", "alice", option, proxy, "--site", "GitHub", "--no-color"],
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert f"invalid {option} URL" in err


@pytest.mark.asyncio
async def test_cli_gateway_error_redacts_credentials(tmp_path, monkeypatch, capsys):
    from maigret import db_updater
    from maigret import maigret as cli

    secret = "s3cret-tor-pass"
    proxy = f"user:{secret}@127.0.0.1:9050"

    def unexpected_database_load(*args, **kwargs):
        pytest.fail("invalid --tor-proxy reached database resolution")

    monkeypatch.setattr(db_updater, "resolve_db_path", unexpected_database_load)
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        ["maigret", "alice", "--tor-proxy", proxy, "--site", "GitHub", "--no-color"],
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 2
    captured = capsys.readouterr()
    combined = captured.out + captured.err
    assert "invalid --tor-proxy URL" in captured.err
    assert secret not in combined


@pytest.mark.parametrize(
    "proxy, option",
    [
        ("socks5://127.0.0.1:9050", "--tor-proxy"),
        ("http://127.0.0.1:4444", "--i2p-proxy"),
    ],
)
def test_validate_proxy_url_names_the_option(proxy, option):
    assert validate_proxy_url(proxy, option=option) is None
    error = validate_proxy_url("garbage", option=option)
    assert error is not None
    assert error.startswith(f"invalid {option} URL")


def test_validate_proxy_url_default_option_is_unchanged():
    error = validate_proxy_url("garbage")
    assert error is not None
    assert error.startswith("invalid --proxy URL")
