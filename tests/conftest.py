import glob
import logging
import os
import socket

import pytest
from _pytest.mark import Mark

from maigret.sites import MaigretDatabase
from maigret.maigret import setup_arguments_parser
from maigret.settings import Settings
from aiohttp import web


CUR_PATH = os.path.dirname(os.path.realpath(__file__))
JSON_FILE = os.path.join(CUR_PATH, '../maigret/resources/data.json')
SETTINGS_FILE = os.path.join(CUR_PATH, '../maigret/resources/settings.json')
TEST_JSON_FILE = os.path.join(CUR_PATH, 'db.json')
LOCAL_TEST_JSON_FILE = os.path.join(CUR_PATH, 'local.json')
empty_mark = Mark('', (), {})


RESULTS_EXAMPLE = {
    'Reddit': {
        'cookies': None,
        'parsing_enabled': False,
        'url_main': 'https://www.reddit.com/',
        'username': 'Skyeng',
    },
    'GooglePlayStore': {
        'cookies': None,
        'http_status': 200,
        'is_similar': False,
        'parsing_enabled': False,
        'rank': 1,
        'url_main': 'https://play.google.com/store',
        'url_user': 'https://play.google.com/store/apps/developer?id=Skyeng',
        'username': 'Skyeng',
    },
}


def by_slow_marker(item):
    return item.get_closest_marker('slow', default=empty_mark).name


def pytest_collection_modifyitems(items):
    items.sort(key=by_slow_marker, reverse=False)


def get_test_reports_filenames():
    return glob.glob(os.path.join('report_*'), recursive=False)


def remove_test_reports():
    reports_list = get_test_reports_filenames()
    for f in reports_list:
        os.remove(f)
    logging.error(f'Removed test reports {reports_list}')


@pytest.fixture(scope='session')
def default_db():
    return MaigretDatabase().load_from_file(JSON_FILE)


@pytest.fixture(scope='function')
def test_db():
    return MaigretDatabase().load_from_file(TEST_JSON_FILE)


@pytest.fixture(scope='function')
def local_test_db(make_httpserver):
    db = MaigretDatabase().load_from_file(LOCAL_TEST_JSON_FILE)
    # tests/local.json pins its URLs to a historical fixed port; point them at
    # the ephemeral port the shared httpserver fixture actually bound.
    base = f"{make_httpserver.host}:{make_httpserver.port}"
    for site in db.sites:
        for attr in ("url", "url_main", "url_probe"):
            value = getattr(site, attr, None)
            if value and "localhost:8989" in value:
                setattr(site, attr, value.replace("localhost:8989", base))
    return db


@pytest.fixture(autouse=True)
def reports_autoclean():
    remove_test_reports()
    yield
    remove_test_reports()


@pytest.fixture(scope='session')
def settings():
    settings = Settings()
    settings.load([SETTINGS_FILE])
    return settings


@pytest.fixture(scope='session')
def argparser():
    settings = Settings()
    settings.load([SETTINGS_FILE])
    return setup_arguments_parser(settings)


@pytest.fixture(scope="session")
def httpserver_listen_address():
    # Port 0 lets the OS pick a free port: a fixed port breaks the whole suite
    # whenever anything else on the machine already occupies it.
    return ("localhost", 0)


def _unused_localhost_port() -> int:
    """A loopback port that is free right now.

    The test server must listen on the hostname ``localhost`` (the cookies
    under test are scoped to that domain, and cookie jars do not match them
    against a bare IP), so binding port 0 and reading the winner back is not
    an option: on a dual-stack machine each resolved address would get a
    different port. Picking the port first keeps every stack on the same one.
    A hardcoded port, by contrast, fails the test whenever anything else on
    the machine already listens there, which says nothing about the code.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
async def cookie_test_server_url():
    """Serve /cookies on a free localhost port and yield its URL."""
    async def handle_cookies(request):
        print(f"Received cookies: {request.cookies}")
        cookies_dict = {k: v for k, v in request.cookies.items()}
        return web.json_response({'cookies': cookies_dict})

    app = web.Application()
    app.router.add_get('/cookies', handle_cookies)
    runner = web.AppRunner(app)
    await runner.setup()
    port = _unused_localhost_port()
    server = web.TCPSite(runner, host='localhost', port=port)
    await server.start()
    yield f'http://localhost:{port}/cookies'
    await runner.cleanup()
import glob
import logging
import os
import socket

import pytest
from _pytest.mark import Mark

from maigret.sites import MaigretDatabase
from maigret.maigret import setup_arguments_parser
from maigret.settings import Settings
from aiohttp import web


CUR_PATH = os.path.dirname(os.path.realpath(__file__))
JSON_FILE = os.path.join(CUR_PATH, '../maigret/resources/data.json')
SETTINGS_FILE = os.path.join(CUR_PATH, '../maigret/resources/settings.json')
TEST_JSON_FILE = os.path.join(CUR_PATH, 'db.json')
LOCAL_TEST_JSON_FILE = os.path.join(CUR_PATH, 'local.json')
empty_mark = Mark('', (), {})


RESULTS_EXAMPLE = {
    'Reddit': {
        'cookies': None,
        'parsing_enabled': False,
        'url_main': 'https://www.reddit.com/',
        'username': 'Skyeng',
    },
    'GooglePlayStore': {
        'cookies': None,
        'http_status': 200,
        'is_similar': False,
        'parsing_enabled': False,
        'rank': 1,
        'url_main': 'https://play.google.com/store',
        'url_user': 'https://play.google.com/store/apps/developer?id=Skyeng',
        'username': 'Skyeng',
    },
}


def by_slow_marker(item):
    return item.get_closest_marker('slow', default=empty_mark).name


def pytest_collection_modifyitems(items):
    items.sort(key=by_slow_marker, reverse=False)


def get_test_reports_filenames():
    return glob.glob(os.path.join('report_*'), recursive=False)


def remove_test_reports():
    reports_list = get_test_reports_filenames()
    for f in reports_list:
        os.remove(f)
    logging.error(f'Removed test reports {reports_list}')


@pytest.fixture(scope='session')
def default_db():
    return MaigretDatabase().load_from_file(JSON_FILE)


@pytest.fixture(scope='function')
def test_db():
    return MaigretDatabase().load_from_file(TEST_JSON_FILE)


@pytest.fixture(scope='function')
def local_test_db(make_httpserver):
    db = MaigretDatabase().load_from_file(LOCAL_TEST_JSON_FILE)
    # tests/local.json pins its URLs to a historical fixed port; point them at
    # the ephemeral port the shared httpserver fixture actually bound.
    base = f"{make_httpserver.host}:{make_httpserver.port}"
    for site in db.sites:
        for attr in ("url", "url_main", "url_probe"):
            value = getattr(site, attr, None)
            if value and "localhost:8989" in value:
                setattr(site, attr, value.replace("localhost:8989", base))
    return db


@pytest.fixture(autouse=True)
def reports_autoclean():
    remove_test_reports()
    yield
    remove_test_reports()


@pytest.fixture(scope='session')
def settings():
    settings = Settings()
    settings.load([SETTINGS_FILE])
    return settings


@pytest.fixture(scope='session')
def argparser():
    settings = Settings()
    settings.load([SETTINGS_FILE])
    return setup_arguments_parser(settings)


@pytest.fixture(scope="session")
def httpserver_listen_address():
    # Port 0 lets the OS pick a free port: a fixed port breaks the whole suite
    # whenever anything else on the machine already occupies it.
    return ("localhost", 0)


def _unused_localhost_port() -> int:
    """A loopback port that is free right now.

    The test server must listen on the hostname ``localhost`` (the cookies
    under test are scoped to that domain, and cookie jars do not match them
    against a bare IP), so binding port 0 and reading the winner back is not
    an option: on a dual-stack machine each resolved address would get a
    different port. Picking the port first keeps every stack on the same one.
    A hardcoded port, by contrast, fails the test whenever anything else on
    the machine already listens there, which says nothing about the code.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
async def cookie_test_server_url():
    """Serve /cookies on a free localhost port and yield its URL."""
    async def handle_cookies(request):
        print(f"Received cookies: {request.cookies}")
        cookies_dict = {k: v for k, v in request.cookies.items()}
        return web.json_response({'cookies': cookies_dict})

    app = web.Application()
    app.router.add_get('/cookies', handle_cookies)
    runner = web.AppRunner(app)
    await runner.setup()
    port = _unused_localhost_port()
    server = web.TCPSite(runner, host='localhost', port=port)
    await server.start()
    yield f'http://localhost:{port}/cookies'
    await runner.cleanup()


import socket

import pytest as _pytest


@_pytest.fixture(autouse=True)
def _no_network_in_fast_tests(request, monkeypatch):
    """Tests not marked `slow` must run offline (pytest.ini promise).

    Localhost stays reachable for pytest-httpserver and local fixtures;
    anything further fails loudly instead of silently depending on the
    network.
    """
    if request.node.get_closest_marker('slow'):
        return
    real_connect = socket.socket.connect

    def guarded_connect(self, address):
        host = address[0] if isinstance(address, tuple) else address
        if host not in ('127.0.0.1', 'localhost', '::1', '::ffff:127.0.0.1'):
            raise RuntimeError(
                f"non-slow test {request.node.nodeid} tried to reach {host!r}; "
                "mark it slow or mock the call"
            )
        return real_connect(self, address)

    monkeypatch.setattr(socket.socket, 'connect', guarded_connect)
