"""A malformed --proxy must fail at startup, without leaking credentials."""

import logging

import pytest

from maigret.utils import redact_proxy_url, validate_proxy_url


@pytest.mark.parametrize(
    "proxy, expected",
    [
        ("http://127.0.0.1:8080", "http://127.0.0.1:8080"),
        (
            "http://user:s3cret@127.0.0.1:8080",
            "http://***:***@127.0.0.1:8080",
        ),
        ("socks5://alice@127.0.0.1:1080", "socks5://***@127.0.0.1:1080"),
        ("notaurl", "notaurl"),
        ("user:s3cret@host", "***:***@host"),
        (
            "http://proxy.example.com:8080/path@v2",
            "http://proxy.example.com:8080/path@v2",
        ),
        (
            "http://proxy.example.com:8080?user=a@b",
            "http://proxy.example.com:8080?user=a@b",
        ),
        (
            "http://proxy.example.com:8080#tag@v2",
            "http://proxy.example.com:8080#tag@v2",
        ),
        (
            "http://user:s3cret@proxy.example.com:8080/a@b?k=x@y#f@z",
            "http://***:***@proxy.example.com:8080/a@b?k=x@y#f@z",
        ),
        (
            "http://user:p@ss@proxy.example.com:8080/path@v2",
            "http://***:***@proxy.example.com:8080/path@v2",
        ),
        (
            "http://user:s3cret@[::1]:8080/path@v2",
            "http://***:***@[::1]:8080/path@v2",
        ),
        (
            "proxy.example.com:8080/path@v2",
            "proxy.example.com:8080/path@v2",
        ),
        (
            "user:s3cret@proxy.example.com:8080/path@v2",
            "***:***@proxy.example.com:8080/path@v2",
        ),
    ],
)
def test_redact_proxy_url_hides_userinfo(proxy, expected):
    assert redact_proxy_url(proxy) == expected
    assert "s3cret" not in redact_proxy_url(proxy)
    assert "p@ss" not in redact_proxy_url(proxy)
    assert "alice" not in redact_proxy_url("socks5://alice@127.0.0.1:1080")


@pytest.mark.parametrize(
    "proxy",
    [
        "http://127.0.0.1:8080",
        "socks4://127.0.0.1:1080",
        "socks5://127.0.0.1:1080",
        "socks5h://127.0.0.1:1080",
        "socks5://user:s3cret@127.0.0.1:1080",
        "http://[::1]:8080",
    ],
)
def test_validate_proxy_url_accepts_supported_values(proxy):
    assert validate_proxy_url(proxy) is None


@pytest.mark.parametrize(
    "proxy",
    [
        "notaurl",
        "http://",
        "socks5://",
        "ftp://127.0.0.1:8080",
        "user:s3cret@127.0.0.1:8080",
    ],
)
def test_validate_proxy_url_rejects_malformed_values(proxy):
    error = validate_proxy_url(proxy)
    assert error is not None
    assert error.startswith("invalid --proxy URL")
    assert "s3cret" not in error


@pytest.mark.parametrize(
    "proxy",
    [
        "notaurl",
        "http://",
        "ftp://127.0.0.1:8080",
        "https://127.0.0.1:18099",
        "socks4a://127.0.0.1:18099",
        "http://127.0.0.1",
        "http://[::1",
    ],
)
@pytest.mark.asyncio
async def test_cli_rejects_invalid_proxy_before_any_check(
    proxy, tmp_path, monkeypatch, capsys
):
    from maigret import db_updater
    from maigret import maigret as cli

    def unexpected_database_load(*args, **kwargs):
        pytest.fail("invalid --proxy reached database resolution")

    monkeypatch.setattr(db_updater, "resolve_db_path", unexpected_database_load)
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        ["maigret", "alice", "--proxy", proxy, "--site", "GitHub", "--no-color"],
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "invalid --proxy URL" in err


@pytest.mark.asyncio
async def test_cli_proxy_error_redacts_credentials(tmp_path, monkeypatch, capsys):
    from maigret import db_updater
    from maigret import maigret as cli

    secret = "s3cret-proxy-pass"
    proxy = f"myscheme://user:{secret}@example.com:1080"

    def unexpected_database_load(*args, **kwargs):
        pytest.fail("invalid --proxy reached database resolution")

    monkeypatch.setattr(db_updater, "resolve_db_path", unexpected_database_load)
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        ["maigret", "alice", "--proxy", proxy, "--site", "GitHub", "--no-color"],
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 2
    captured = capsys.readouterr()
    combined = captured.out + captured.err
    assert "invalid --proxy URL" in captured.err
    assert secret not in combined
    assert "user:" not in combined
    assert "***:***@example.com:1080" in captured.err


@pytest.mark.asyncio
async def test_cli_redacts_credentials_in_using_the_proxy_line(
    tmp_path, monkeypatch, capsys
):
    """A valid --proxy with userinfo must still hide the password in the print."""
    from maigret import db_updater
    from maigret import maigret as cli

    secret = "s3cret-proxy-pass"
    proxy = f"http://user:{secret}@127.0.0.1:8080"

    def stop_after_proxy_print(*args, **kwargs):
        raise SystemExit(0)

    monkeypatch.setattr(db_updater, "resolve_db_path", stop_after_proxy_print)
    monkeypatch.setattr(logging.getLogger("maigret"), "level", logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        ["maigret", "alice", "--proxy", proxy, "--site", "GitHub", "--no-color"],
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 0
    captured = capsys.readouterr()
    combined = captured.out + captured.err
    assert "Using the proxy: http://***:***@127.0.0.1:8080" in captured.out
    assert secret not in combined
    assert "user:" not in combined


def test_validate_proxy_url_rejects_https_scheme():
    error = validate_proxy_url("https://127.0.0.1:18099")
    assert error is not None
    assert error.startswith("invalid --proxy URL 'https://127.0.0.1:18099'")
    assert "scheme 'https' is not supported" in error
    assert "https," not in error.split("supported", 1)[1]


def test_validate_proxy_url_rejects_socks4a_scheme():
    error = validate_proxy_url("socks4a://127.0.0.1:18099")
    assert error is not None
    assert error.startswith("invalid --proxy URL 'socks4a://127.0.0.1:18099'")
    assert "scheme 'socks4a' is not supported" in error
    assert "socks4a" not in error.split("supported", 1)[1]


def test_validate_proxy_url_rejects_url_without_port():
    error = validate_proxy_url("http://127.0.0.1")
    assert error is not None
    assert error.startswith("invalid --proxy URL 'http://127.0.0.1'")
    assert "must include a valid port" in error


def test_validate_proxy_url_rejects_non_numeric_port():
    error = validate_proxy_url("http://127.0.0.1:abc")
    assert error is not None
    assert error.startswith("invalid --proxy URL 'http://127.0.0.1:abc'")
    assert "must include a valid port" in error


def test_validate_proxy_url_rejects_malformed_ipv6():
    error = validate_proxy_url("http://[::1")
    assert error is not None
    assert error.startswith("invalid --proxy URL 'http://[::1'")


def test_validate_proxy_url_accepts_bracketed_ipv6_with_port():
    assert validate_proxy_url("http://[::1]:8080") is None
    assert validate_proxy_url("socks5://[::1]:1080") is None


def test_validate_proxy_url_keeps_host_when_path_contains_at_sign():
    no_port = validate_proxy_url("http://proxy.example.com/path@v2")
    assert no_port is not None
    assert "'http://proxy.example.com/path@v2'" in no_port
    assert "***" not in no_port

    bad_scheme = validate_proxy_url(
        "ftp://user:s3cret@proxy.example.com:8080/a@b?k=x@y"
    )
    assert bad_scheme is not None
    assert "'ftp://***:***@proxy.example.com:8080/a@b?k=x@y'" in bad_scheme
    assert "s3cret" not in bad_scheme
