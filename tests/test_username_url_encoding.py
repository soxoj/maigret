"""Usernames go into site URLs as one path segment, never as extra segments (#459)."""
import asyncio
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from maigret.checking import maigret
from maigret.result import MaigretCheckStatus
from maigret.sites import MaigretSite
from maigret.utils import (
    decode_percent_username,
    has_dot_segment,
    is_plausible_username,
    quote_username,
)


@pytest.mark.parametrize(
    "name, expected",
    [
        ("%D0%90%D0%BB%D0%B5%D0%BA%D1%81%D0%B0%D0%BD%D0%B4%D1%80", "Александр"),
        ("alice%20smith", "alice smith"),
        ("alice", "alice"),
        ("100%", "100%"),            # lone percent sign: not an escape
        ("a%2", "a%2"),
        ("50%off", "50%off"),        # "%of" is not a hex escape
        ("%FF%FE", "%FF%FE"),        # not UTF-8: left as typed
        ("%20", "%20"),              # would decode to blank
    ],
)
def test_decode_percent_username(name, expected):
    assert decode_percent_username(name) == expected


@pytest.mark.parametrize("name", [".", "..", "...", "a/b", "a\\b"])
def test_dot_and_separator_values_are_not_plausible_usernames(name):
    assert not is_plausible_username(name)


@pytest.mark.parametrize(
    "name, expected",
    [
        (".", True),
        ("..", True),
        ("../admin", True),
        ("a/../b", True),
        ("a/./b", True),
        # names a site can really have, including a path inside the name
        ("alice", False),
        ("a.b", False),
        ("..a", False),
        ("...", False),
        ("tube/lily89", False),
        ("Александр", False),
        ("alice smith", False),
    ],
)
def test_has_dot_segment(name, expected):
    assert has_dot_segment(name) is expected


class _PathLog(BaseHTTPRequestHandler):
    """Records the raw path each request arrives with."""

    protocol_version = "HTTP/1.1"
    paths: list = []

    def do_GET(self):
        type(self).paths.append(self.path)
        body = b"ok"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def local_site():
    """A local HTTP server and the URL template of a site on it."""
    _PathLog.paths = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _PathLog)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        yield base, _PathLog.paths
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _site(base):
    return MaigretSite(
        "Example", {"urlMain": base, "url": base + "/users/{username}"}
    )


async def _search(name, base):
    return await maigret(
        username=name,
        site_dict={"Example": _site(base)},
        logger=logging.getLogger(__name__),
        timeout=5,
    )


@pytest.mark.parametrize(
    "name", ["alice", "Александр", "alice smith", "tube/lily89"]
)
async def test_the_request_goes_to_the_path_the_report_names(name, local_site):
    """What the client puts on the wire is what the report says it asked for."""
    base, seen = local_site
    results = await _search(name, base)

    expected = "/users/" + quote_username(name)
    assert set(seen) == {expected}
    assert results["Example"]["url_user"] == base + expected


@pytest.mark.parametrize("name", [".", "..", "../admin", "a/../b"])
async def test_dot_segment_names_are_refused_before_any_request(name, local_site):
    """Such a name would be asked about a different page, so nothing is sent."""
    base, seen = local_site
    results = await _search(name, base)

    assert seen == []
    assert results == {}


def test_cli_skips_dot_segment_names(tmp_path, monkeypatch):
    """The command line drops the name, including one pasted as %2E%2E."""
    import maigret.maigret as m
    from maigret.maigret import main

    seen = []

    async def fake_search(*args, **kwargs):
        seen.append(kwargs['username'])
        return {}

    monkeypatch.setattr(m, 'maigret', fake_search)
    monkeypatch.setattr(
        'sys.argv',
        ['maigret', '.', '..', '../admin', '%2E%2E', 'alice',
         '--no-progressbar', '--no-recursion', '--no-extracting',
         '--db', 'tests/db.json', '--top-sites', '1', '--no-autoupdate'],
    )
    try:
        asyncio.run(main())
    except SystemExit:
        pass
    assert seen == ['alice']


def test_web_form_drops_dot_segment_names():
    from werkzeug.datastructures import MultiDict
    from maigret.web.app import parse_usernames

    form = MultiDict(
        {'usernames': '%D0%90%D0%BB%D0%B5%D0%BA alice, .. ../admin %2E%2E 100%'}
    )
    assert parse_usernames(form) == ['Алек', 'alice', '100%']


def test_cli_decodes_percent_encoded_names_from_args_and_input_file(tmp_path, monkeypatch):
    """The command line and --input-file agree, and --ignore-ids matches either spelling."""
    import maigret.maigret as m
    from maigret.maigret import main

    seen = []

    async def fake_search(*args, **kwargs):
        seen.append(kwargs['username'])
        return {}

    monkeypatch.setattr(m, 'maigret', fake_search)
    names = tmp_path / 'names.txt'
    names.write_text('%D0%91%D0%BE%D1%80%D0%B8%D1%81\nplain\n', encoding='utf-8')
    monkeypatch.setattr(
        'sys.argv',
        ['maigret', '%D0%90%D0%BB%D0%B5%D0%BA', '--input-file', str(names),
         '--ignore-ids', 'plain', '--no-progressbar', '--no-recursion', '--no-extracting',
         '--db', 'tests/db.json', '--top-sites', '1', '--no-autoupdate'],
    )
    try:
        asyncio.run(main())
    except SystemExit:
        pass
    assert 'Алек' in seen and 'Борис' in seen
    assert 'plain' not in seen


@pytest.mark.parametrize(
    "fields",
    [
        {"url": "http://{username}.example.com/"},
        {
            "url": "http://example.com/{username}",
            "urlProbe": "http://{username}.example.com/",
        },
    ],
)
async def test_username_with_a_slash_is_not_checked_as_a_subdomain(fields, monkeypatch):
    asked = []

    async def resolve(self, host, port=0, family=0):
        asked.append(host)
        raise OSError("no network in tests")

    monkeypatch.setattr("aiohttp.resolver.ThreadedResolver.resolve", resolve)
    site = MaigretSite("Example", {"urlMain": "http://example.com", **fields})

    results = await maigret(
        username="some/name",
        site_dict={"Example": site},
        logger=logging.getLogger(__name__),
        timeout=5,
        dns_resolver="threaded",
    )

    assert asked == []
    assert results["Example"]["status"].status == MaigretCheckStatus.ILLEGAL
