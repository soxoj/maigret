"""Maigret command-line arguments parsing tests"""

import asyncio
import copy
import json
import logging
import sys
from argparse import Namespace
from typing import Dict, Any
from unittest import mock

import pytest
from werkzeug.wrappers import Response

from maigret import maigret as maigret_module
from maigret.maigret import setup_arguments_parser
from maigret.settings import SETTINGS_FILES_PATHS, Settings

DEFAULT_ARGS: Dict[str, Any] = {
    'all_sites': False,
    'auto_disable': False,
    'connections': 100,
    'cookie_file': None,
    'csv': False,
    'db_file': 'resources/data.json',
    'debug': False,
    'dns_resolver': 'async',
    'diagnose': False,
    'disable_extracting': False,
    'disable_recursive_search': False,
    'enrich': False,
    'folderoutput': 'reports',
    'html': False,
    'graph': False,
    'neo4j': False,
    'id_type': 'username',
    'input_file': None,
    'ignore_ids_list': [],
    'info': False,
    'json': '',
    'new_site_to_submit': False,
    'no_color': False,
    'no_progressbar': False,
    'parse_url': '',
    'pdf': False,
    'permute': False,
    'print_check_errors': False,
    'confidence': False,
    'print_not_found': False,
    'proxy': None,
    'reports_sorting': 'default',
    'retries': 0,
    'self_check': False,
    'site_list': [],
    'stats': False,
    'tags': '',
    'exclude_tags': '',
    'timeout': 30,
    'tor_proxy': 'socks5://127.0.0.1:9050',
    'i2p_proxy': 'http://127.0.0.1:4444',
    'top_sites': 500,
    'txt': False,
    'use_disabled_sites': False,
    'username': [],
    'verbose': False,
    'web': None,
    'with_domains': False,
    'xmind': False,
    'md': False,
    'ai': False,
    'ai_model': 'gpt-5.4',
    'no_autoupdate': False,
    'force_update': False,
    'cloudflare_bypass': False,
    'keywords': [],
    'dns_resolver': 'async',
}


def test_args_search_mode(argparser):
    args = argparser.parse_args('username'.split())

    assert args.username == ['username']

    want_args = dict(DEFAULT_ARGS)
    want_args.update({'username': ['username']})

    for arg in vars(args):
        assert getattr(args, arg) == want_args[arg]


def test_args_search_mode_several_usernames(argparser):
    args = argparser.parse_args('username1 username2'.split())

    assert args.username == ['username1', 'username2']

    want_args = dict(DEFAULT_ARGS)
    want_args.update({'username': ['username1', 'username2']})

    for arg in vars(args):
        assert getattr(args, arg) == want_args[arg]


def test_args_input_file(argparser):
    args = argparser.parse_args('--input-file ids.txt'.split())

    assert args.username == []
    assert args.input_file == 'ids.txt'

    want_args = dict(DEFAULT_ARGS)
    want_args.update({'input_file': 'ids.txt'})

    for arg in vars(args):
        assert getattr(args, arg) == want_args[arg]


def test_args_self_check_mode(argparser):
    args = argparser.parse_args('--self-check --site GitHub'.split())

    want_args = dict(DEFAULT_ARGS)
    want_args.update(
        {
            'self_check': True,
            'site_list': ['GitHub'],
            'username': [],
        }
    )

    for arg in vars(args):
        assert getattr(args, arg) == want_args[arg]


def test_args_multiple_sites(argparser):
    args = argparser.parse_args(
        '--site GitHub VK --site PornHub --site Taringa,Steam'.split()
    )

    want_args = dict(DEFAULT_ARGS)
    want_args.update(
        {
            'site_list': ['GitHub', 'PornHub', 'Taringa,Steam'],
            'username': ['VK'],
        }
    )

    for arg in vars(args):
        assert getattr(args, arg) == want_args[arg]


def test_args_exclude_tags(argparser):
    args = argparser.parse_args('--exclude-tags porn,dating username'.split())

    want_args = dict(DEFAULT_ARGS)
    want_args.update(
        {
            'exclude_tags': 'porn,dating',
            'username': ['username'],
        }
    )

    for arg in vars(args):
        assert getattr(args, arg) == want_args[arg]


def test_args_tags_with_exclude_tags(argparser):
    args = argparser.parse_args('--tags coding --exclude-tags porn username'.split())

    want_args = dict(DEFAULT_ARGS)
    want_args.update(
        {
            'tags': 'coding',
            'exclude_tags': 'porn',
            'username': ['username'],
        }
    )

    for arg in vars(args):
        assert getattr(args, arg) == want_args[arg]


def test_args_web_port(argparser):
    assert argparser.parse_args(['--web', '6000']).web == 6000


def test_args_web_without_port_uses_settings(settings):
    custom = copy.copy(settings)
    custom.web_interface_port = 8080

    assert setup_arguments_parser(custom).parse_args(['--web']).web == 8080


@pytest.fixture
def restore_maigret_log_level():
    # main() sets the 'maigret' logger level; later caplog-based tests depend on it.
    logger = logging.getLogger('maigret')
    level = logger.level
    yield
    logger.setLevel(level)


@pytest.mark.parametrize('cli_args', [['--web'], ['--web', '0']])
async def test_web_mode_runs_on_settings_port(cli_args, restore_maigret_log_level):
    real_load = Settings.load

    def load_with_custom_port(self, paths=None):
        # Only the bundled settings, so a developer's ~/.maigret/settings.json cannot interfere.
        result = real_load(self, SETTINGS_FILES_PATHS[:1])
        self.web_interface_port = 8080
        return result

    with mock.patch.object(Settings, 'load', load_with_custom_port), mock.patch.object(
        sys, 'argv', ['maigret', '--no-autoupdate', *cli_args]
    ), mock.patch('maigret.web.app.app.run') as run:
        await maigret_module.main()

    assert run.call_args.kwargs['port'] == 8080


def test_format_run_flags_joins_normalized_tags():
    """Report headers must show `--tags a,b`, not a Python list repr.

    main() normalizes args.tags to a list before reports are written; the
    f-string used to render the list itself into markdown and AI reports.
    """
    from maigret.maigret import format_run_flags

    args = Namespace(tags=['gaming', 'photo'], site_list=['GitHub'], all_sites=False)
    assert format_run_flags(args) == ['--tags gaming,photo', '--site GitHub']


def test_format_run_flags_accepts_string_tags():
    from maigret.maigret import format_run_flags

    args = Namespace(tags='gaming', site_list=[], all_sites=True)
    assert format_run_flags(args) == ['--tags gaming', '--all-sites']


def test_format_run_flags_empty():
    from maigret.maigret import format_run_flags

    args = Namespace(tags=[], site_list=[], all_sites=False)
    assert format_run_flags(args) == []


@pytest.mark.parametrize('folder', ['out{x}', 'out{1}', 'out}{', '{username}'])
async def test_report_folder_with_braces(folder, tmp_path, restore_maigret_log_level):
    """A folder name with braces must not break the report file name template."""

    async def fake_search(**kwargs):
        return {}

    out = tmp_path / folder
    with mock.patch.object(
        sys,
        'argv',
        ['maigret', '--no-autoupdate', '--csv', '-fo', str(out), 'alice'],
    ), mock.patch.object(maigret_module, 'maigret', fake_search):
        await maigret_module.main()

    assert (out / 'report_alice.csv').exists()


def test_usage_names_the_program_maigret(argparser):
    """Same usage line from `python -m maigret` and the installed command, so
    man page generators (help2man) and docs get the right name."""
    assert argparser.format_usage().startswith("usage: maigret ")


# The block for scripts and AI agents: shown in --help and on a bad argument


def test_help_ends_with_the_agents_block(argparser):
    from maigret.maigret import AGENTS_HELP

    assert argparser.format_help().rstrip().endswith(AGENTS_HELP)


@pytest.mark.parametrize(
    "argv",
    [
        ['--username', 'user'],  # the flag agents guess most often
        ['user', '--no-such-flag'],
        ['user', '--top-sites', 'many'],  # a bad value, not a bad flag
    ],
)
def test_argument_error_prints_the_agents_block(argparser, capsys, argv):
    from maigret.maigret import AGENTS_HELP

    with pytest.raises(SystemExit) as e:
        argparser.parse_args(argv)

    assert e.value.code == 2
    err = capsys.readouterr().err
    assert 'error:' in err
    assert err.rstrip().endswith(AGENTS_HELP)


def test_agents_block_names_only_real_options(argparser):
    """Every --flag the block advertises must be accepted by the parser."""
    import re

    from maigret.maigret import AGENTS_HELP

    known = {o for a in argparser._actions for o in a.option_strings}
    advertised = set(re.findall(r'(?<![\w-])--?[A-Za-z][\w-]*', AGENTS_HELP))
    advertised.discard('--username')  # named as the flag that does not exist
    assert advertised and advertised <= known, advertised - known
    assert '--username' not in known


def test_agents_block_command_parses(argparser):
    """The command line shown in the block is a valid one."""
    from maigret.maigret import AGENTS_HELP

    line = next(l for l in AGENTS_HELP.splitlines() if l.strip().startswith('maigret '))
    args = argparser.parse_args(line.split()[1:])
    assert args.username == ['USERNAME']
    assert args.json == 'ndjson' and args.folderoutput == './out'
    assert args.no_color and args.no_progressbar


def test_agents_block_fits_a_terminal():
    from maigret.maigret import AGENTS_HELP
    from maigret.notify import AGENTS_DOCS_URL

    assert AGENTS_DOCS_URL in AGENTS_HELP
    assert max(len(l) for l in AGENTS_HELP.splitlines()) <= 80


@pytest.mark.parametrize('tags_value', [',', ' ', ' , ,'])
@pytest.mark.asyncio
async def test_a_tags_filter_that_names_nothing_stops_the_run(
    tags_value, tmp_path, monkeypatch, capsys
):
    """--tags with nothing usable left must not widen the search to every site.

    An empty list means "no filter", so a typo like `--tags ","` used to start
    a full scan of the top sites instead of stopping as main does.
    """
    import logging

    from maigret import maigret as cli

    monkeypatch.setattr(logging.getLogger('maigret'), 'level', logging.NOTSET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        'sys.argv', ['maigret', 'alice', '--tags', tags_value, '--no-color']
    )

    with pytest.raises(SystemExit) as exc:
        await cli.main()

    assert exc.value.code == 2
    assert 'names no tag' in capsys.readouterr().err


@pytest.mark.parametrize(
    "flag,module", [("xmind", "xmind"), ("graph", "pyvis"), ("pdf", "xhtml2pdf")]
)
def test_optional_report_backend_missing_fails_before_the_search(
    argparser, monkeypatch, capsys, flag, module
):
    """A missing optional report package must stop the run up front."""
    import importlib.util

    real_find_spec = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda name, *a, **k: None if name == module else real_find_spec(name, *a, **k),
    )
    args = argparser.parse_args(["someuser", f"--{flag}"])

    with pytest.raises(SystemExit) as exc:
        maigret_module.check_optional_report_backends(args, argparser)

    assert exc.value.code == 2
    assert "optional" in capsys.readouterr().err


def test_optional_report_backends_present_pass_silently(argparser):
    args = argparser.parse_args(["someuser", "--xmind", "--graph"])
    maigret_module.check_optional_report_backends(args, argparser)


def test_netrc_is_not_used(
    httpserver, tmp_path, monkeypatch, restore_maigret_log_level
):
    from maigret.maigret import main

    netrc = tmp_path / 'netrc'
    netrc.write_text('default login me password secret\n', encoding='utf-8')
    netrc.chmod(0o600)
    monkeypatch.setenv('NETRC', str(netrc))
    seen = []

    def page(request):
        seen.append(request.headers.get('Authorization'))
        return Response('ok')

    httpserver.expect_request('/alice').respond_with_handler(page)
    db = tmp_path / 'db.json'
    db.write_text(
        json.dumps(
            {
                'sites': {
                    'Example': {
                        'urlMain': httpserver.url_for('/'),
                        'url': httpserver.url_for('/') + '{username}',
                        'checkType': 'status_code',
                        'usernameClaimed': 'alice',
                        'usernameUnclaimed': 'noonewouldeverusethis7',
                    }
                },
                'engines': {},
                'tags': [],
            }
        ),
        encoding='utf-8',
    )
    monkeypatch.chdir(tmp_path)
    for arguments in (
        ['alice', '--db', str(db)],
        ['--parse', httpserver.url_for('/alice'), '--db', str(db)],
    ):
        monkeypatch.setattr(
            sys, 'argv', ['maigret', *arguments, '--no-autoupdate', '--no-progressbar']
        )
        try:
            asyncio.run(main())
        except SystemExit:
            pass

    assert len(seen) >= 2
    assert set(seen) == {None}
