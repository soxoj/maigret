"""
Maigret main module
"""

import asyncio
import importlib.util
import logging
import os
import sys
from urllib.parse import urlparse
import platform
import requests
from argparse import ArgumentParser, ArgumentTypeError, RawDescriptionHelpFormatter
from http.cookiejar import MozillaCookieJar
from typing import Any, Dict, Iterator, List, Optional, Tuple
import os.path as path
from maigret.utils import (
    extract_usernames,
    get_random_user_agent,
    read_input_file,
    split_tag_list,
)

try:
    from socid_extractor import extract, parse
except ImportError as e:
    raise ImportError(
        "Missing dependency: socid_extractor\n\n"
        "If installed from PyPI:\n"
        "    pip install -U maigret\n\n"
        "If running from a cloned repository:\n"
        "    pip install -e .\n\n"
        "Then run Maigret as:\n"
        "    python -m maigret <username>"
    ) from e

try:
    from socid_extractor.main import HEADERS
except ImportError:
    # Not a documented export, a later version may move it
    HEADERS = {}


from .__version__ import __version__
from .checking import (
    REQUESTS_TRANSPORT,
    normalize_proxy_scheme,
    timeout_check,
    SUPPORTED_IDS,
    self_check,
    BAD_CHARS,
    maigret,
    build_cloudflare_bypass_config,
)
from . import errors
from .notify import (
    AGENTS_DOCS_URL,
    QueryNotifyPrint,
    print_donate_banner,
    print_intro_banner,
    printable_fields,
)
from .report import (
    save_csv_report,
    save_xmind_report,
    save_html_report,
    save_pdf_report,
    generate_report_context,
    save_txt_report,
    SUPPORTED_JSON_REPORT_FORMATS,
    save_json_report,
    get_plaintext_report,
    sort_report_by_data_points,
    save_graph_report,
    save_neo4j_report,
    save_markdown_report,
)
from .result import SiteResult
from .activation import load_activation_cache, save_activation_cache
from .sites import MaigretDatabase, normalize_site_url
from .submit import Submitter
from .utils import (
    close_name_matches,
    decode_percent_username,
    get_dict_ascii_tree,
    has_dot_segment,
    redact_proxy_url,
    report_filename_part,
    validate_proxy_url,
)
from .settings import Settings
from .permutator import Permute


def _fetch_page(url, headers, timeout, proxy) -> str:
    if not proxy:
        page, _ = parse(url, cookies_str='', headers=headers, timeout=timeout)
        return page

    # socid_extractor.parse() takes no proxy, so make the same request here
    request_headers = dict(HEADERS or {'User-Agent': get_random_user_agent()})
    request_headers.update(headers)
    proxy = normalize_proxy_scheme(proxy, REQUESTS_TRANSPORT)
    response = requests.get(
        url,
        headers=request_headers,
        proxies={'http': proxy, 'https': proxy},
        timeout=timeout,
    )
    return response.text


def extract_ids_from_page(url, logger, timeout=5, proxy=None) -> dict:
    results = {}
    # url, headers
    reqs: List[Tuple[str, set]] = [(url, set())]
    try:
        # temporary workaround for URL mutations MVP
        from socid_extractor import mutate_url

        reqs += list(mutate_url(url))
    except Exception as e:
        logger.warning(e)

    for i, req in enumerate(reqs):
        url, headers = req
        print(f'Scanning webpage by URL {url}...')
        try:
            page = _fetch_page(url, headers, timeout, proxy)
        except requests.exceptions.RequestException as e:
            if i == 0:
                # The page the user asked for: let the caller report it.
                raise
            # A failing mutation must not sink the IDs already extracted from
            # the other URLs.
            logger.warning(f'Failed to parse {url}: {e}')
            continue
        logger.debug(page)
        info = extract(page)
        if not info:
            print('Nothing extracted')
        else:
            print(get_dict_ascii_tree(printable_fields(info.items()), new_line=False), ' ')
        for k, v in info.items():
            # keys containing "username" are owned by extract_usernames() below,
            # which validates them; adding them here would bypass that check
            if "username" not in k and k in SUPPORTED_IDS:
                results[v] = k

        for username in extract_usernames(info, logger):
            results[username] = 'username'

    return results


def _iter_result_ids(
    results: Dict[str, SiteResult], db: MaigretDatabase
) -> Iterator[Tuple[str, str]]:
    """Yield typed targets without collapsing equal values from different sites."""
    for dictionary in results.values():
        yield from (dictionary.get('ids_usernames') or {}).items()
        for url in dictionary.get('ids_links', []):
            yield from db.extract_ids_from_url(url).items()


def extract_ids_from_results(results: Dict[str, SiteResult], db: MaigretDatabase) -> dict:
    # Keep the public mapping API; CLI traversal uses the lossless pairs above.
    return dict(_iter_result_ids(results, db))


AGENTS_HELP = (
    "For scripts and AI agents:\n"
    "  maigret USERNAME -J ndjson -fo ./out --no-color --no-progressbar\n"
    "  USERNAME is positional, there is no --username flag.\n"
    "  --print-errors tells a blocked or failed check from a real miss.\n"
    "  [?] results are similar-name guesses, not confirmed accounts.\n"
    "  --confidence tags each account high, medium or low; check low ones.\n"
    "  Found accounts are printed as they come, one `[+] Site: URL` line each.\n"
    "  ./out/report_USERNAME_ndjson.json is written only when the scan ends.\n"
    "  A full -a scan takes minutes: raise the timeout or run it in the background.\n"
    f"  More: {AGENTS_DOCS_URL}"
)


def setup_arguments_parser(settings: Settings):
    from aiohttp import __version__ as aiohttp_version
    from requests import __version__ as requests_version
    from socid_extractor import __version__ as socid_version

    version_string = '\n'.join(
        [
            f'%(prog)s {__version__}',
            f'Socid-extractor:  {socid_version}',
            f'Aiohttp:  {aiohttp_version}',
            f'Requests:  {requests_version}',
            f'Python:  {platform.python_version()}',
        ]
    )

    class Parser(ArgumentParser):
        def error(self, message):
            # most callers that get here guessed a flag without reading --help
            super().error(f"{message}\n\n{AGENTS_HELP}")

    parser = Parser(
        prog="maigret",
        formatter_class=RawDescriptionHelpFormatter,
        description=f"Maigret v{__version__}\n"
        "Documentation: https://maigret.readthedocs.io/\n"
        "All settings are also configurable through files, see docs.",
        epilog=AGENTS_HELP,
    )
    parser.add_argument(
        "username",
        nargs='*',
        metavar="USERNAMES",
        help="One or more usernames to search by.",
    )
    parser.add_argument(
        "--input-file",
        dest="input_file",
        metavar="PATH",
        help="Read identifiers from a file, one per line ('-' for stdin). "
        "A line can carry its own id type, e.g. vk_id:12345.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=version_string,
        help="Display version information and dependencies.",
    )
    parser.add_argument(
        "--timeout",
        action="store",
        metavar='TIMEOUT',
        dest="timeout",
        type=timeout_check,
        default=settings.timeout,
        help="Time in seconds to wait for response to requests "
        f"(default {settings.timeout}s). "
        "A longer timeout will be more likely to get results from slow sites. "
        "On the other hand, this may cause a long delay to gather all results. ",
    )
    parser.add_argument(
        "--retries",
        action="store",
        type=int,
        metavar='RETRIES',
        default=settings.retries_count,
        help="Attempts to restart temporarily failed requests.",
    )
    parser.add_argument(
        "-n",
        "--max-connections",
        action="store",
        type=int,
        dest="connections",
        default=settings.max_connections,
        help=f"Allowed number of concurrent connections (default {settings.max_connections}).",
    )
    parser.add_argument(
        "--dns-resolver",
        dest="dns_resolver",
        default="async",
        choices=("async", "threaded"),
        help=(
            "DNS resolver to use. 'async' (default) uses aiohttp's AsyncResolver "
            "(via aiodns/c-ares) — fastest under high concurrency. 'threaded' uses "
            "the OS getaddrinfo via a threadpool — slower, but respects the system "
            "DNS configuration. Switch to 'threaded' if you see "
            "'Could not contact DNS servers' for every site (issue #2688)."
        ),
    )
    parser.add_argument(
        "--no-recursion",
        action="store_true",
        dest="disable_recursive_search",
        default=(not settings.recursive_search),
        help="Disable recursive search by additional data extracted from pages.",
    )
    parser.add_argument(
        "--no-extracting",
        action="store_true",
        dest="disable_extracting",
        default=(not settings.info_extracting),
        help="Disable parsing pages for additional data and other usernames.",
    )
    parser.add_argument(
        "--enrich",
        action="store_true",
        default=False,
        help="Fetch secondary API/JSON endpoints derived from profile URLs "
        "(via socid_extractor url_mutations) and merge extracted fields into "
        "results. Off by default; adds extra HTTP requests per claimed site.",
    )
    parser.add_argument(
        "--id-type",
        dest="id_type",
        default='username',
        choices=SUPPORTED_IDS,
        help="Specify identifier(s) type (default: username).",
    )
    parser.add_argument(
        "--permute",
        action="store_true",
        default=False,
        help="Permute at least 2 usernames to generate more possible usernames.",
    )
    parser.add_argument(
        "--db",
        metavar="DB_FILE",
        dest="db_file",
        default=settings.sites_db_path,
        help="Load Maigret database from a JSON file or HTTP web resource.",
    )
    parser.add_argument(
        "--no-autoupdate",
        action="store_true",
        dest="no_autoupdate",
        default=settings.no_autoupdate,
        help="Disable automatic database updates on startup.",
    )
    parser.add_argument(
        "--force-update",
        action="store_true",
        dest="force_update",
        default=False,
        help="Force check for database updates and download if available.",
    )
    parser.add_argument(
        "--cookies-jar-file",
        metavar="COOKIE_FILE",
        dest="cookie_file",
        default=settings.cookie_jar_file,
        help="File with cookies.",
    )
    parser.add_argument(
        "--ignore-ids",
        action="append",
        metavar='IGNORED_IDS',
        dest="ignore_ids_list",
        default=settings.ignore_ids_list,
        help="Do not make search by the specified username or other ids.",
    )
    # reports options
    parser.add_argument(
        "--folderoutput",
        "-fo",
        dest="folderoutput",
        default=settings.reports_path,
        metavar="PATH",
        help="If using multiple usernames, the output of the results will be saved to this folder.",
    )
    parser.add_argument(
        "--proxy",
        "-p",
        metavar='PROXY_URL',
        action="store",
        dest="proxy",
        default=settings.proxy_url,
        help="Make requests over a proxy. e.g. socks5://127.0.0.1:1080 "
        "(socks5:// and socks5h:// are equivalent, both resolve at the proxy)",
    )
    parser.add_argument(
        "--tor-proxy",
        metavar='TOR_PROXY_URL',
        action="store",
        default=settings.tor_proxy_url,
        help="Specify URL of your Tor gateway. Default is socks5://127.0.0.1:9050",
    )
    parser.add_argument(
        "--i2p-proxy",
        metavar='I2P_PROXY_URL',
        action="store",
        default=settings.i2p_proxy_url,
        help="Specify URL of your I2P gateway. Default is http://127.0.0.1:4444",
    )
    parser.add_argument(
        "--with-domains",
        action="store_true",
        default=settings.domain_search,
        help="Enable (experimental) feature of checking domains on usernames.",
    )
    parser.add_argument(
        "--cloudflare-bypass",
        action="store_true",
        default=False,
        help="Enable Cloudflare webgate bypass for sites with protection cf_js_challenge / cf_firewall / webgate. "
             "Requires a local CloudflareBypassForScraping instance (see settings.json -> cloudflare_bypass.modules[0].url).",
    )

    filter_group = parser.add_argument_group(
        'Site filtering', 'Options to set site search scope'
    )
    filter_group.add_argument(
        "-a",
        "--all-sites",
        action="store_true",
        dest="all_sites",
        default=settings.scan_all_sites,
        help="Use all sites for scan.",
    )
    filter_group.add_argument(
        "--top-sites",
        action="store",
        default=settings.top_sites_count,
        metavar="N",
        type=int,
        help="Count of sites for scan ranked by Alexa Top (default: 500).",
    )
    filter_group.add_argument(
        "--tags", dest="tags", default='', help="Specify tags of sites (see `--stats`)."
    )
    filter_group.add_argument(
        "--exclude-tags",
        dest="exclude_tags",
        default='',
        help="Specify tags to exclude from search (blacklist).",
    )
    filter_group.add_argument(
        "--keywords",
        nargs='+',
        metavar='KEYWORD',
        dest="keywords",
        default=[],
        help="Specify keywords to search for in HTML content. Sites containing both username AND any keyword get special highlighting. e.g. --keywords tech python",
    )
    filter_group.add_argument(
        "--site",
        action="append",
        metavar='SITE_NAME',
        dest="site_list",
        default=settings.scan_sites_list,
        help="Limit analysis to just the specified sites (multiple option).",
    )
    filter_group.add_argument(
        "--use-disabled-sites",
        action="store_true",
        default=settings.scan_disabled_sites,
        help="Use disabled sites to search (may cause many false positives).",
    )

    modes_group = parser.add_argument_group(
        'Operating modes',
        'Various functions except the default search by a username. '
        'Modes are executed sequentially in the order of declaration.',
    )
    modes_group.add_argument(
        "--parse",
        dest="parse_url",
        default='',
        metavar='URL',
        help="Parse page by URL and extract username and IDs to use for search.",
    )
    modes_group.add_argument(
        "--submit",
        metavar='URL',
        type=str,
        dest="new_site_to_submit",
        default=False,
        help="URL of existing profile in new site to submit.",
    )
    modes_group.add_argument(
        "--self-check",
        action="store_true",
        default=settings.self_check_enabled,
        help="Do self check for sites and database. Use --auto-disable to disable failing sites.",
    )
    modes_group.add_argument(
        "--auto-disable",
        action="store_true",
        default=False,
        help="With --self-check: automatically disable sites that fail checks.",
    )
    modes_group.add_argument(
        "--diagnose",
        action="store_true",
        default=False,
        help="With --self-check: print detailed diagnosis for each failing site.",
    )
    modes_group.add_argument(
        "--stats",
        action="store_true",
        default=False,
        help="Show database statistics (most frequent sites engines and tags).",
    )
    modes_group.add_argument(
        "--web",
        metavar='PORT',
        type=int,
        nargs='?',  # Optional PORT value
        const=settings.web_interface_port,  # PORT when `--web` is given without a value
        default=None,  # Explicitly set default to None
        help="Launch the web interface on the specified port "
        "(default: web_interface_port from settings, 5000 out of the box).",
    )
    output_group = parser.add_argument_group(
        'Output options', 'Options to change verbosity and view of the console output'
    )
    output_group.add_argument(
        "--print-not-found",
        action="store_true",
        dest="print_not_found",
        default=settings.print_not_found,
        help="Print sites where the username was not found.",
    )
    output_group.add_argument(
        "--print-errors",
        action="store_true",
        dest="print_check_errors",
        default=settings.print_check_errors,
        help="Print errors messages: connection, captcha, site country ban, etc.",
    )
    output_group.add_argument(
        "--confidence",
        action="store_true",
        default=False,
        help="Show a confidence level (high, medium, low) for every found "
        "account. The level is always written to JSON reports.",
    )
    output_group.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        dest="verbose",
        default=False,
        help="Display extra information and metrics.",
    )
    output_group.add_argument(
        "--info",
        "-vv",
        action="store_true",
        dest="info",
        default=False,
        help="Display extra/service information and metrics.",
    )
    output_group.add_argument(
        "--debug",
        "-vvv",
        "-d",
        action="store_true",
        dest="debug",
        default=False,
        help="Display extra/service/debug information and metrics, save responses in debug.log.",
    )
    output_group.add_argument(
        "--no-color",
        action="store_true",
        dest="no_color",
        default=(not settings.colored_print),
        help="Don't color terminal output",
    )
    output_group.add_argument(
        "--no-progressbar",
        action="store_true",
        dest="no_progressbar",
        default=(not settings.show_progressbar),
        help="Don't show progressbar.",
    )

    report_group = parser.add_argument_group(
        'Report formats', 'Supported formats of report files'
    )
    report_group.add_argument(
        "-T",
        "--txt",
        action="store_true",
        dest="txt",
        default=settings.txt_report,
        help="Create a TXT report (one report per username).",
    )
    report_group.add_argument(
        "-C",
        "--csv",
        action="store_true",
        dest="csv",
        default=settings.csv_report,
        help="Create a CSV report (one report per username).",
    )
    report_group.add_argument(
        "-H",
        "--html",
        action="store_true",
        dest="html",
        default=settings.html_report,
        help="Create an HTML report file (general report on all usernames).",
    )
    report_group.add_argument(
        "-X",
        "--xmind",
        action="store_true",
        dest="xmind",
        default=settings.xmind_report,
        help=(
            "Generate a legacy XML XMind mindmap with a manifest for modern "
            "readers (one report per username)."
        ),
    )
    report_group.add_argument(
        "-P",
        "--pdf",
        action="store_true",
        dest="pdf",
        default=settings.pdf_report,
        help="Generate a PDF report (general report on all usernames).",
    )
    report_group.add_argument(
        "-M",
        "--md",
        action="store_true",
        dest="md",
        default=settings.md_report,
        help="Generate a Markdown report (general report on all usernames).",
    )
    report_group.add_argument(
        "-G",
        "--graph",
        action="store_true",
        dest="graph",
        default=settings.graph_report,
        help="Generate a graph report (general report on all usernames).",
    )
    report_group.add_argument(
        "--neo4j",
        action="store_true",
        dest="neo4j",
        default=settings.neo4j_report,
        help="Generate a Neo4j Cypher report (general report on all usernames).",
    )
    report_group.add_argument(
        "-J",
        "--json",
        action="store",
        metavar='TYPE',
        dest="json",
        default=settings.json_report_type,
        choices=SUPPORTED_JSON_REPORT_FORMATS,
        help=f"Generate a JSON report of specific type: {', '.join(SUPPORTED_JSON_REPORT_FORMATS)}"
        " (one report per username).",
    )

    report_group.add_argument(
        "--ai",
        action="store_true",
        dest="ai",
        default=False,
        help="Generate an AI-powered analysis of the search results using OpenAI API. "
        "Requires OPENAI_API_KEY env var or openai_api_key in settings.",
    )
    report_group.add_argument(
        "--ai-model",
        dest="ai_model",
        default=settings.openai_model,
        help="OpenAI model to use for AI analysis (default: gpt-5.4).",
    )

    parser.add_argument(
        "--reports-sorting",
        default=settings.report_sorting,
        choices=('default', 'data'),
        help="Method of results sorting in reports (default: in order of getting the result)",
    )
    return parser


def _reports_directory_problem(report_dir: str, error: OSError) -> str:
    """Name what is actually wrong with the reports directory.

    The exception text alone misleads: a path that is a regular file fails with
    EEXIST, so the old message told the user "File exists" about a directory
    that cannot exist.
    """
    if os.path.exists(report_dir) and not os.path.isdir(report_dir):
        return 'a file with that name is in the way, not a directory'
    if isinstance(error, PermissionError):
        return 'permission denied'
    return error.strerror or str(error)


def _warn_unusable_reports_dir(query_notify, report_dir: str, problem: str) -> None:
    query_notify.warning(
        f'Could not use the reports directory {report_dir}: {problem}.', '!'
    )
    if os.environ.get('SNAP'):
        query_notify.warning(
            'The snap can only write under your home directory or a connected '
            'removable drive. Run maigret from a folder under your home, '
            'or pass -fo PATH.',
            '!',
        )
    else:
        query_notify.warning(
            'Run maigret from a writable directory, or pass -fo PATH.', '!'
        )


def _reports_dir_is_writable(report_dir: str) -> bool:
    """True when a report file can actually be created in the directory."""
    import tempfile

    try:
        with tempfile.NamedTemporaryFile(
            dir=report_dir, prefix='.maigret-write-test-', suffix='.tmp'
        ):
            pass
    except OSError:
        return False
    return True


def save_db_safely(db: MaigretDatabase, db_file: str, logger) -> bool:
    """Persist the sites database, tolerating a read-only installation.

    The bundled database lives inside the package, so on a system-wide
    install (distro package, snap, /nix/store) its directory belongs to
    root or is mounted read-only. Returns False instead of raising, so a
    run that already produced its report doesn't die on a cache write.
    """
    # save_to_file() writes nothing for a database loaded from a URL
    if '://' in db_file:
        return False
    try:
        db.save_to_file(db_file)
        return True
    except OSError as e:
        logger.debug(f'Could not write the database to {db_file}: {e}')
        return False


def _known_site_identifiers(db: MaigretDatabase) -> List[str]:
    """Site names, source names, and main URLs that ``--site`` can match."""
    names: List[str] = []
    seen = set()
    for site in db.sites:
        for value in (site.name, site.source, site.url_main):
            if not value:
                continue
            key = value.strip().lower()
            if key not in seen:
                names.append(value)
                seen.add(key)
    return names


def _known_tag_identifiers(db: MaigretDatabase) -> List[str]:
    """Values that ``--tags`` can match: tags, engines, protocols, and 'disabled'."""
    names: List[str] = []
    seen = set()

    def add(value):
        if not value:
            return
        key = str(value).lower()
        if key not in seen:
            names.append(str(value))
            seen.add(key)

    add("disabled")
    for tag in db._tags:
        add(tag)
    for engine in db.engines:
        add(engine.name)
    for site in db.sites:
        for tag in site.tags:
            add(tag)
        if isinstance(site.engine, str):
            add(site.engine)
        add(site.protocol)
    return names


def _warn_unknown_filters(query_notify, kind: str, values: List[str], known: List[str]) -> None:
    """Name unknown --site/--tags values and suggest close matches."""
    known_lower = {item.strip().lower() for item in known}
    known_urls = (
        {u for u in (normalize_site_url(item) for item in known) if u}
        if kind == "site"
        else set()
    )
    for value in values:
        normalized = value.strip().lower()
        normalized_url = normalize_site_url(value) if kind == "site" else ""
        if normalized in known_lower or (normalized_url and normalized_url in known_urls):
            continue
        message = f"Unknown {kind}: {value}"
        suggestions = close_name_matches(value, known)
        if suggestions:
            message += f". Did you mean {', '.join(suggestions)}?"
        query_notify.warning(message)


def format_run_flags(args) -> List[str]:
    """Render the active search filters as CLI-style flags for report headers.

    ``args.tags`` is normalized to a list early in main(), so interpolating it
    directly would put a Python list repr (``--tags ['a', 'b']``) into
    user-facing markdown and AI reports. Join it back to the comma-separated
    form the flag itself accepts.
    """
    flags = []
    if args.tags:
        tags = ','.join(args.tags) if isinstance(args.tags, list) else str(args.tags)
        flags.append(f"--tags {tags}")
    if args.site_list:
        flags.append(f"--site {','.join(args.site_list)}")
    if args.all_sites:
        flags.append("--all-sites")
    return flags


def _check_int_option(
    value,
    option: str,
    *,
    min_value: int,
    max_value: Optional[int] = None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ArgumentTypeError(f"{option} must be an integer, got {value!r}")
    if max_value is not None and not (min_value <= value <= max_value):
        raise ArgumentTypeError(
            f"{option} must be between {min_value} and {max_value}, got {value}"
        )
    if value < min_value:
        if min_value == 0:
            raise ArgumentTypeError(f"{option} must be zero or greater")
        if min_value == 1:
            raise ArgumentTypeError(f"{option} must be greater than zero")
        raise ArgumentTypeError(f"{option} must be at least {min_value}, got {value}")
    return value


def check_optional_report_backends(args, arg_parser):
    """Optional report backends: fail before a long search, not after it."""
    for flag, module, package in (
        ("xmind", "xmind", "XMind"),
        ("graph", "pyvis", "pyvis"),
        ("pdf", "xhtml2pdf", "maigret[pdf]"),
    ):
        if getattr(args, flag) and importlib.util.find_spec(module) is None:
            arg_parser.error(
                f"--{flag} needs the optional '{package}' package "
                f"(pip install '{package}')"
            )


async def main():
    # aiohttp and requests read ~/.netrc on their own. Maigret doesn't use it.
    os.environ['NETRC'] = os.devnull

    # Logging
    log_level = logging.ERROR
    logging.basicConfig(
        format='[%(filename)s:%(lineno)d] %(levelname)-3s  %(asctime)s %(message)s',
        datefmt='%H:%M:%S',
        level=log_level,
    )
    logger = logging.getLogger('maigret')
    logger.setLevel(log_level)

    # Load settings
    settings = Settings()
    settings_loaded, err = settings.load()

    if not settings_loaded:
        logger.error(err)
        sys.exit(3)

    arg_parser = setup_arguments_parser(settings)
    args = arg_parser.parse_args()
    # --timeout is checked by timeout_check, but argparse only runs a type
    # converter on a default when that default is a string. A numeric timeout
    # from a settings file is used as it is, so a negative one makes every
    # request fail and the run still exits 0, and null ends in a traceback.
    try:
        args.timeout = timeout_check(args.timeout)
    except ArgumentTypeError as e:
        arg_parser.error(str(e))
    except TypeError:
        arg_parser.error(f"Timeout '{args.timeout}' must be a number.")
    try:
        args.retries = _check_int_option(args.retries, "--retries", min_value=0)
        args.connections = _check_int_option(
            args.connections, "--max-connections", min_value=1
        )
    except ArgumentTypeError as e:
        arg_parser.error(str(e))
    if args.proxy:
        proxy_error = validate_proxy_url(args.proxy)
        if proxy_error:
            arg_parser.error(proxy_error)
    # Same check for the Tor and I2P gateways. A malformed value used to
    # surface only inside each worker, as a traceback per site, and the run
    # still ended with exit code 0. An empty value keeps meaning "no gateway".
    for option, gateway in (
        ("--tor-proxy", args.tor_proxy),
        ("--i2p-proxy", args.i2p_proxy),
    ):
        if gateway:
            gateway_error = validate_proxy_url(gateway, option=option)
            if gateway_error:
                arg_parser.error(gateway_error)
    try:
        args.top_sites = _check_int_option(args.top_sites, "--top-sites", min_value=0)
    except ArgumentTypeError as e:
        arg_parser.error(str(e))
    check_optional_report_backends(args, arg_parser)
    if args.permute and args.id_type == 'username':
        permute_names = {u for u in args.username if u and u != '-'}
        if len(permute_names) > Permute.MAX_ELEMENTS:
            arg_parser.error(
                f"--permute accepts at most {Permute.MAX_ELEMENTS} usernames, "
                f"got {len(permute_names)}"
            )

    input_entries: List[Tuple[str, Optional[str]]] = []
    if args.input_file:
        try:
            input_entries = read_input_file(args.input_file, SUPPORTED_IDS)
        except OSError as e:
            arg_parser.error(f"can't read input file: {e}")
        except UnicodeDecodeError as e:
            # The file is read as UTF-8. A list saved as Latin-1 or as UTF-16
            # (Notepad "Unicode") used to end in a crash report instead.
            arg_parser.error(
                f"can't read input file: {args.input_file}: {e}; "
                "save it as UTF-8"
            )

    if args.cookie_file:
        if not os.path.isfile(args.cookie_file):
            arg_parser.error(f"can't read cookie file: {args.cookie_file}")
        try:
            MozillaCookieJar(args.cookie_file).load(
                ignore_discard=True, ignore_expires=True
            )
        except (OSError, ValueError) as e:
            # OSError covers LoadError for a file that is not in Netscape
            # format; a binary file makes the parser raise UnicodeDecodeError,
            # which is a ValueError, and used to end in a traceback.
            arg_parser.error(f"can't read cookie file: {args.cookie_file}: {e}")

    # Resolve Cloudflare webgate config (CLI flag OR settings.cloudflare_bypass.enabled)
    cf_bypass_config = build_cloudflare_bypass_config(
        settings, force_enable=args.cloudflare_bypass
    )
    if cf_bypass_config:
        modules_summary = ", ".join(
            f"{m.get('name', m.get('method'))}({m.get('url')})"
            for m in cf_bypass_config["modules"]
        )
        logger.info(
            f"Cloudflare webgate active: triggers={cf_bypass_config['trigger_protection']}, "
            f"modules=[{modules_summary}]"
        )

    # Re-set logging level based on args
    if args.debug:
        log_level = logging.DEBUG
    elif args.info:
        log_level = logging.INFO
    elif args.verbose:
        log_level = logging.WARNING
    logger.setLevel(log_level)

    # Usernames initial list. Shell quoting leaves whitespace on a value
    # easily (maigret "alice " or an empty variable expanded into an argument),
    # and a value that is only whitespace is not a username: it used to be
    # searched for like any other.
    usernames = {}
    for raw in args.username:
        u = raw.strip()
        if not u or u == '-':
            continue
        # A name pasted URL-encoded is searched as the real name (#459)
        name = decode_percent_username(u) if args.id_type == 'username' else u
        if u in args.ignore_ids_list or name in args.ignore_ids_list:
            continue
        usernames[name] = args.id_type
    original_usernames = ""
    if args.permute and len(usernames) > 1 and args.id_type == 'username':
        original_usernames = " ".join(usernames.keys())
        usernames = Permute(usernames).gather(method='strict')

    # Target identity includes the type: the same value can name unrelated IDs.
    targets = dict.fromkeys(usernames.items())

    # Added after permutation on purpose: a file can hold thousands of names and
    # ids of several types, and permuting those makes no sense.
    for value, id_type in input_entries:
        id_type = id_type or args.id_type
        name = decode_percent_username(value) if id_type == 'username' else value
        if value not in args.ignore_ids_list and name not in args.ignore_ids_list:
            targets[(name, id_type)] = None

    # A command-line argument or stdin that is not valid UTF-8 reaches Python
    # with surrogate escapes (sys.argv and sys.stdin decode with
    # surrogateescape). Such a name cannot be put in a URL: quote_username
    # raised UnicodeEncodeError for every site, each check ended as "Request
    # failed" and the run still exited 0.
    for name, _ in targets:
        if any("\ud800" <= char <= "\udfff" for char in name):
            arg_parser.error(f"username {ascii(name)} is not valid UTF-8")

    parsing_enabled = not args.disable_extracting
    recursive_search_enabled = not args.disable_recursive_search

    # Make prompts
    if args.proxy is not None:
        print("Using the proxy: " + redact_proxy_url(args.proxy))
    if args.with_domains and args.proxy:
        print(
            "Warning: domain checks (--with-domains) are skipped: DNS lookups "
            "cannot go through the proxy."
        )


    if args.parse_url:
        try:
            extracted_ids = extract_ids_from_page(
                args.parse_url, logger, timeout=args.timeout, proxy=args.proxy
            )
        except requests.exceptions.RequestException as error:
            arg_parser.error(f"can't parse page {args.parse_url}: {error}")
        targets.update(dict.fromkeys(extracted_ids.items()))

    if args.tags:
        tags_given = args.tags
        args.tags = split_tag_list(args.tags)
        if not args.tags:
            # --tags was given and nothing usable is left of it. An empty list
            # means "no filter", so carrying on would widen the search to every
            # site; a typo in the filter must not do that.
            arg_parser.error(
                f"--tags {tags_given!r} names no tag, so there are no sites to check"
            )

    if args.exclude_tags:
        args.exclude_tags = split_tag_list(args.exclude_tags)
    else:
        args.exclude_tags = []

    from .db_updater import (
        BUNDLED_DB_PATH,
        force_update,
        remember_local_site,
        resolve_db_path,
    )

    if args.force_update:
        force_update(
            meta_url=settings.db_update_meta_url,
            color=not args.no_color,
            proxy=args.proxy,
        )

    try:
        db_file = resolve_db_path(
            db_file_arg=args.db_file,
            no_autoupdate=args.no_autoupdate or args.force_update,
            meta_url=settings.db_update_meta_url,
            check_interval_hours=settings.autoupdate_check_interval_hours,
            color=not args.no_color,
            proxy=args.proxy,
        )
    except FileNotFoundError as e:
        logger.error(str(e))
        sys.exit(2)

    if args.top_sites == 0 or args.all_sites:
        args.top_sites = sys.maxsize

    # Create notify object for query results.
    query_notify = QueryNotifyPrint(
        result=None,
        verbose=args.verbose,
        print_found_only=not args.print_not_found,
        skip_check_errors=not args.print_check_errors,
        color=not args.no_color,
        silent=args.ai,
        show_confidence=args.confidence,
    )

    if args.enrich:
        query_notify.enrich(
            "--enrich is experimental feature, it might make extra requests to get more information"
        )

    print_intro_banner(no_color=args.no_color, silent=args.ai)
    print_donate_banner(no_color=args.no_color, silent=args.ai)

    # Create object with all information about sites we are aware of.
    try:
        db = MaigretDatabase().load_from_path(db_file, proxy=args.proxy)
        query_notify.success(f'Using sites database: {db_file} ({len(db.sites)} sites)')
    except Exception as e:
        # Only an explicit --db should abort. The autoupdate cache
        # (CACHED_DB_PATH from _best_local) is also not the bundled file,
        # but a schema-broken cache must keep falling back to bundled.
        user_passed_custom_db = args.db_file != "resources/data.json"
        if user_passed_custom_db:
            arg_parser.error(
                f"Custom database could not be loaded: {db_file}: {e}"
            )
        logger.warning(f"Failed to load database from {db_file}: {e}")
        if db_file != BUNDLED_DB_PATH:
            query_notify.warning(
                f'Falling back to bundled database: {BUNDLED_DB_PATH}'
            )
            db = MaigretDatabase().load_from_path(BUNDLED_DB_PATH)
            query_notify.success(
                f'Using sites database: {BUNDLED_DB_PATH} ({len(db.sites)} sites)'
            )
        else:
            raise

    activation_baseline = load_activation_cache(db, logger)

    # --parse only searches the IDs found in the page. The GitHub API, which
    # socid_extractor reads for a GitHub profile, does not return the login,
    # so --parse https://github.com/<name> ended with "No usernames to check".
    # The URL itself names the account, so read it the same way profile links
    # found during a search are read.
    if args.parse_url:
        url_ids = db.extract_ids_from_url(args.parse_url)
        # facebook.com/profile.php?id=<n> names the account in the query, not
        # in the path, but the Facebook pattern reads the script name as the
        # username and would search for "profile.php".
        parsed_url = urlparse(args.parse_url)
        host = (parsed_url.hostname or "").lower()
        if (
            (host == "facebook.com" or host.endswith(".facebook.com"))
            and parsed_url.path.rstrip("/").lower().endswith("/profile.php")
        ):
            url_ids.pop("profile.php", None)
        targets.update(dict.fromkeys(url_ids.items()))

    get_top_sites_for_id = lambda x: db.ranked_sites_dict(
        top=args.top_sites,
        tags=args.tags,
        excluded_tags=args.exclude_tags,
        names=args.site_list,
        disabled=args.use_disabled_sites,
        id_type=x,
    )

    site_data = get_top_sites_for_id(args.id_type)

    if args.site_list:
        _warn_unknown_filters(
            query_notify, "site", args.site_list, _known_site_identifiers(db)
        )
    if args.tags:
        _warn_unknown_filters(
            query_notify, "tag", args.tags, _known_tag_identifiers(db)
        )

    if args.new_site_to_submit:
        submitter = Submitter(db=db, logger=logger, settings=settings, args=args)
        is_submitted = await submitter.dialog(args.new_site_to_submit, args.cookie_file)
        if is_submitted and not save_db_safely(db, db_file, logger):
            query_notify.warning(
                f'The new site was not saved: {db_file} is not writable'
            )
        elif is_submitted and args.db_file == "resources/data.json":
            # the next database update replaces the file it was saved to
            site = submitter.added_site
            if site:
                remember_local_site(site.name, site.strip_engine_data().json)
        await submitter.close()

    # Database self-checking
    if args.self_check:
        if len(site_data) == 0:
            query_notify.warning(
                'No sites to self-check with the current filters! Exiting...'
            )
            return

        query_notify.success(
            f'Maigret sites database self-check started for {len(site_data)} sites...'
        )
        check_result = await self_check(
            db,
            site_data,
            logger,
            proxy=args.proxy,
            max_connections=args.connections,
            tor_proxy=args.tor_proxy,
            i2p_proxy=args.i2p_proxy,
            cookies=args.cookie_file,
            auto_disable=args.auto_disable,
            diagnose=args.diagnose,
            no_progressbar=args.no_progressbar,
            cloudflare_bypass=cf_bypass_config,
            dns_resolver=args.dns_resolver,
            timeout=args.timeout,
        )

        is_need_update = check_result.get('needs_update', False)

        if is_need_update:
            if input('Do you want to save changes permanently? [Yn]\n').lower() in (
                'y',
                '',
            ):
                if save_db_safely(db, db_file, logger):
                    print('Database was successfully updated.')
                else:
                    print(f'Database was not updated: {db_file} is not writable.')
            else:
                print('Updates will be applied only for current search session.')

        if args.verbose or args.debug:
            query_notify.info(
                'Scan sessions flags stats: ' + str(db.get_scan_stats(site_data))
            )

    # Database statistics
    if args.stats:
        print(db.get_db_stats())

    # The reports directory is only needed when a report is going to be
    # written. A run that writes none (--stats, --self-check, a scan with no
    # report flags) must not fail because the folder is unusable.
    will_write_report = any(
        (
            args.xmind,
            args.csv,
            args.txt,
            args.json,
            args.html,
            args.pdf,
            args.md,
            args.graph,
            args.neo4j,
        )
    )

    report_dir = path.join(os.getcwd(), args.folderoutput)

    if will_write_report:
        # Make reports folder if it does not exist
        try:
            os.makedirs(report_dir, exist_ok=True)
        except OSError as e:
            logger.error(str(e))
            _warn_unusable_reports_dir(
                query_notify, report_dir, _reports_directory_problem(report_dir, e)
            )
            sys.exit(2)

        # An existing directory can still be unusable, and finding that out
        # when the first report is written turns into a traceback after the
        # whole scan has run. Check before the search starts.
        if not os.path.isdir(report_dir):
            _warn_unusable_reports_dir(
                query_notify, report_dir, 'it is not a directory'
            )
            sys.exit(2)

        if not _reports_dir_is_writable(report_dir):
            _warn_unusable_reports_dir(query_notify, report_dir, 'it is not writable')
            sys.exit(2)

    # Define one report filename template
    # The template goes through str.format below, so braces in the folder name
    # (for example from -fo or the current directory) must be escaped.
    report_filepath_tpl = (
        path.join(report_dir, 'report_').replace('{', '{{').replace('}', '}}')
        + '{username}{postfix}'
    )

    # Web interface
    if args.web is not None:
        from maigret.web.app import app

        app.config["MAIGRET_DB_FILE"] = db_file
        app.config["PROXY_URL"] = args.proxy
        app.config["TOR_PROXY_URL"] = args.tor_proxy
        app.config["I2P_PROXY_URL"] = args.i2p_proxy
        app.config["CLOUDFLARE_BYPASS"] = args.cloudflare_bypass
        app.config["DNS_RESOLVER"] = args.dns_resolver
        if args.cookie_file:
            app.config["COOKIES_FILE"] = args.cookie_file

        # args.web is either the specified port or web_interface_port from settings
        port = args.web if args.web else settings.web_interface_port

        # Out of range, the port is not refused: a negative one ends in an
        # OverflowError traceback, and one above 65535 is taken modulo 65536,
        # so the server comes up on a port nobody asked for.
        try:
            port = _check_int_option(
                port, "--web port", min_value=1, max_value=65535
            )
        except ArgumentTypeError as e:
            arg_parser.error(str(e))

        # Host configuration: secure by default, but allow override via environment
        host = os.getenv('FLASK_HOST', '127.0.0.1')
        if host not in ('127.0.0.1', 'localhost', '::1') and not os.getenv(
            'MAIGRET_WEB_PASSWORD'
        ):
            query_notify.warning(
                'No password is set for the web interface. Set MAIGRET_WEB_PASSWORD, '
                'or with Docker publish the port to this computer only '
                f'(-p 127.0.0.1:{port}:{port}).'
            )
        app.run(host=host, port=port)
        return

    if not targets:
        # Nothing to search for. Actions that only need the database (--stats,
        # --self-check) and the '-' magic value exit quietly, as before. But
        # when a search was asked for and nothing usable survived, exiting 0
        # told a script that piped an empty list that the scan had succeeded.
        asked_for_a_search = (
            bool([u for u in args.username if u.strip() != '-'])
            or bool(args.input_file)
        )
        if not asked_for_a_search:
            query_notify.warning('No usernames to check, exiting.')
            sys.exit(0)
        arg_parser.error(
            'no usernames to check: pass at least one username, or - to load '
            'the database and exit'
        )

    if len(usernames) > 1 and args.permute and args.id_type == 'username':
        query_notify.warning(
            f"{len(usernames)} permutations from {original_usernames} to check..."
            + get_dict_ascii_tree(usernames, prepend="\t")
        )

    if args.ai:
        from .ai import resolve_api_key

        if not resolve_api_key(settings):
            query_notify.warning(
                'AI analysis requires an OpenAI API key. '
                'Set OPENAI_API_KEY environment variable or add '
                'openai_api_key to settings.json.'
            )
            sys.exit(1)

    target_site_count = len(
        {name for t in {t for _, t in targets} for name in get_top_sites_for_id(t)}
    )
    if not target_site_count:
        query_notify.warning('No sites to check, exiting!')
        sys.exit(2)

    if args.ai:
        query_notify.warning(
            f'Starting AI-assisted search on top {target_site_count} sites from the Maigret database...'
        )
    else:
        query_notify.warning(
            f'Starting a search on top {target_site_count} sites from the Maigret database...'
        )
        if not args.all_sites:
            query_notify.warning(
                'You can run search by full list of sites with flag `-a`', '!'
            )

    already_checked = set()
    general_results: List[Any] = []
    interrupted = False

    # Install our own SIGINT handler. asyncio.run installs a default one
    # that cancels the main task on first Ctrl+C and raises KeyboardInterrupt
    # on the second — but the cancellation gets buried inside the executor's
    # gather/queue cleanup and doesn't bubble up to our `except CancelledError`
    # below until a SECOND press. Owning the signal directly lets us:
    #   1) cancel the in-flight search task on the FIRST press,
    #   2) fall through to report generation,
    #   3) exit hard on a second press if the user changes their mind.
    import signal as _signal
    _interrupt_count = [0]
    _current_search_task: List[Any] = [None]
    _orig_sigint = _signal.getsignal(_signal.SIGINT)

    def _on_sigint(signum, frame):
        _interrupt_count[0] += 1
        task = _current_search_task[0]
        if _interrupt_count[0] == 1 and task is not None and not task.done():
            # First press: cancel the running search. The cancel propagates
            # as CancelledError to `await maigret(...)` below.
            task.cancel()
            return
        # Second press (or no task running): hard exit. Restore the previous
        # handler and re-raise so __main__.py prints "Maigret interrupted."
        # with exit code 130.
        _signal.signal(_signal.SIGINT, _orig_sigint)
        raise KeyboardInterrupt()

    _signal.signal(_signal.SIGINT, _on_sigint)

    while targets:
        username, id_type = next(iter(targets))
        del targets[(username, id_type)]

        # First Ctrl+C is caught below and sets `interrupted`. Stop pulling
        # new targets from the queue so we fall through to report generation
        # with whatever has already been collected.
        if interrupted:
            break

        target_key = (username.lower(), id_type)
        if target_key in already_checked:
            continue

        already_checked.add(target_key)

        if username in args.ignore_ids_list:
            query_notify.warning(
                f'Skip a search by username {username} cause it\'s marked as ignored.'
            )
            continue

        # check for characters do not supported by sites generally
        found_unsupported_chars = set(BAD_CHARS).intersection(set(username))
        if found_unsupported_chars:
            pretty_chars_str = ','.join(
                map(lambda s: f'"{s}"', found_unsupported_chars)
            )
            query_notify.warning(
                f'Found unsupported URL characters: {pretty_chars_str}, skip search by username "{username}"'
            )
            continue

        # A name with a "." or ".." segment is resolved as a path step by every
        # HTTP client, so the request would leave the profile path the site
        # template asks for: ".." lands on the site root, "a/../b" on "/b".
        # The %-decode above runs first, so a pasted "%2E%2E" is caught here.
        if id_type == 'username' and has_dot_segment(username):
            query_notify.warning(
                f'Skip a search by username "{username}": a "." or ".." path '
                'segment is resolved as a path step, so the request would leave '
                'the profile path.'
            )
            continue

        sites_to_check = get_top_sites_for_id(id_type)

        # Wrap the per-target search in an asyncio.Task so our SIGINT handler
        # can cancel exactly THIS coroutine on first Ctrl+C — not the parent
        # main task, which would also tear down report generation.
        # `partial_results` is the output container that maigret() mutates as
        # site checks complete; on Ctrl+C cancellation it still holds the
        # checks that finished before the cancel, so partial state survives.
        partial_results: Dict[str, SiteResult] = {}
        search_task = asyncio.ensure_future(maigret(
            username=username,
            site_dict=dict(sites_to_check),
            query_notify=query_notify,
            proxy=args.proxy,
            tor_proxy=args.tor_proxy,
            i2p_proxy=args.i2p_proxy,
            timeout=args.timeout,
            is_parsing_enabled=parsing_enabled,
            is_enrich_enabled=args.enrich,
            id_type=id_type,
            debug=args.verbose,
            logger=logger,
            cookies=args.cookie_file,
            forced=args.use_disabled_sites,
            max_connections=args.connections,
            no_progressbar=args.no_progressbar,
            retries=args.retries,
            check_domains=args.with_domains,
            cloudflare_bypass=cf_bypass_config,
            keywords=getattr(args, 'keywords', []),
            dns_resolver=args.dns_resolver,
            output_container=partial_results,
        ))
        _current_search_task[0] = search_task
        try:
            results = await search_task
        except (asyncio.CancelledError, KeyboardInterrupt):
            # First Ctrl+C cancelled `search_task` via our SIGINT handler.
            # Keep whatever partial site checks completed before cancellation
            # so the user gets a meaningful report rather than "0 results".
            interrupted = True
            _current_search_task[0] = None
            results = partial_results
            partial_count = len(partial_results)
            remaining = len(targets) + 1
            total_so_far = partial_count + sum(len(d) for _, _, d in general_results)
            query_notify.warning(
                f'Search interrupted by user (Ctrl+C). Kept {partial_count} '
                f'partial site result(s) for "{username}"; skipping {remaining} '
                f'remaining target(s); generating report from '
                f'{total_so_far} total site result(s) across '
                f'{len(general_results) + 1} username(s). '
                f'Press Ctrl+C again to exit without a report.',
                symbol='!',
            )
        finally:
            _current_search_task[0] = None

        if not args.ai:
            errs = errors.notify_about_errors(
                results, query_notify, show_statistics=args.verbose
            )
            for e in errs:
                query_notify.warning(*e)

        if args.reports_sorting == "data":
            results = sort_report_by_data_points(results)

        general_results.append((username, id_type, results))

        if recursive_search_enabled:
            extracted_targets = list(_iter_result_ids(results, db))
            query_notify.warning(f'Extracted IDs: {dict(extracted_targets)}')
            targets.update(dict.fromkeys(extracted_targets))

        # reporting for a one username
        if args.xmind:
            username = username.replace('/', '_')
            file_username = report_filename_part(username)
            filename = report_filepath_tpl.format(username=file_username, postfix='.xmind')
            save_xmind_report(filename, username, results)
            query_notify.warning(f'XMind report for {username} saved in {filename}')

        if args.csv:
            username = username.replace('/', '_')
            file_username = report_filename_part(username)
            filename = report_filepath_tpl.format(username=file_username, postfix='.csv')
            save_csv_report(filename, username, results)
            query_notify.warning(f'CSV report for {username} saved in {filename}')

        if args.txt:
            username = username.replace('/', '_')
            file_username = report_filename_part(username)
            filename = report_filepath_tpl.format(username=file_username, postfix='.txt')
            save_txt_report(filename, username, results)
            query_notify.warning(f'TXT report for {username} saved in {filename}')

        if args.json:
            username = username.replace('/', '_')
            file_username = report_filename_part(username)
            filename = report_filepath_tpl.format(
                username=file_username, postfix=f'_{args.json}.json'
            )
            save_json_report(filename, username, results, report_type=args.json)
            query_notify.warning(
                f'JSON {args.json} report for {username} saved in {filename}'
            )

    # Restore the original SIGINT handler before report generation. From
    # here on, a Ctrl+C should NOT cancel-and-continue — it should exit.
    _signal.signal(_signal.SIGINT, _orig_sigint)

    # reporting for all the result
    if general_results:
        if interrupted:
            # "Partial results from N username(s)" — disambiguates from the
            # per-site count, which would read confusingly as "N partial
            # results" when N is the username count.
            query_notify.info(
                f'Generating partial results from {len(general_results)} '
                f'username(s) after Ctrl+C...'
            )
        if args.html or args.pdf or args.md:
            query_notify.warning('Generating report info...')
        report_context = generate_report_context(general_results)
        # determine main username
        username = report_context['username']

        if args.html:
            username = username.replace('/', '_')
            file_username = report_filename_part(username)
            filename = report_filepath_tpl.format(
                username=file_username, postfix='_plain.html'
            )
            save_html_report(filename, report_context)
            query_notify.warning(f'HTML report on all usernames saved in {filename}')

        if args.pdf:
            username = username.replace('/', '_')
            file_username = report_filename_part(username)
            filename = report_filepath_tpl.format(username=file_username, postfix='.pdf')
            try:
                save_pdf_report(filename, report_context, proxy=args.proxy)
            except RuntimeError as e:
                query_notify.warning(str(e))
            else:
                query_notify.warning(
                    f'PDF report on all usernames saved in {filename}'
                )

        if args.md:
            username = username.replace('/', '_')
            file_username = report_filename_part(username)
            filename = report_filepath_tpl.format(username=file_username, postfix='.md')
            run_flags = format_run_flags(args)
            run_info = {
                "sites_count": sum(len(d) for _, _, d in general_results),
                "flags": " ".join(run_flags) if run_flags else None,
            }
            save_markdown_report(filename, report_context, run_info=run_info)
            query_notify.warning(f'Markdown report on all usernames saved in {filename}')

        if args.graph:
            username = username.replace('/', '_')
            file_username = report_filename_part(username)
            filename = report_filepath_tpl.format(
                username=file_username, postfix='_graph.html'
            )
            save_graph_report(filename, general_results, db)
            query_notify.warning(f'Graph report on all usernames saved in {filename}')

        if args.neo4j:
            username = username.replace('/', '_')
            file_username = report_filename_part(username)
            filename = report_filepath_tpl.format(
                username=file_username, postfix='_neo4j.cypher'
            )
            save_neo4j_report(filename, general_results, db)
            query_notify.warning(f'Neo4j report on all usernames saved in {filename}')

        if not args.ai:
            text_report = get_plaintext_report(report_context)
            if text_report:
                query_notify.info('Short text report:')
                print(text_report)

        if args.ai:
            from .ai import get_ai_analysis, resolve_api_key
            from .report import generate_markdown_report

            api_key = resolve_api_key(settings)

            run_flags = format_run_flags(args)
            run_info = {
                "sites_count": sum(len(d) for _, _, d in general_results),
                "flags": " ".join(run_flags) if run_flags else None,
            }

            md_report = generate_markdown_report(report_context, run_info=run_info)

            try:
                await get_ai_analysis(
                    api_key=api_key,
                    markdown_report=md_report,
                    model=args.ai_model,
                    api_base_url=getattr(
                        settings, 'openai_api_base_url', 'https://api.openai.com/v1'
                    ),
                    proxy=args.proxy,
                )
            except Exception as e:
                query_notify.warning(f'AI analysis failed: {e}')

    save_activation_cache(db, activation_baseline, logger)


def run():
    try:
        if sys.version_info.minor >= 10:
            asyncio.run(main())
        else:
            loop = asyncio.get_event_loop()
            loop.run_until_complete(main())
    except KeyboardInterrupt:
        print('Maigret is interrupted.')
        sys.exit(1)
    except Exception as e:
        # A traceback helps a developer and confuses most other users,
        # so keep it behind -d.
        if {'-d', '-vvv', '--debug'} & set(sys.argv):
            raise
        print(f'\nMaigret {__version__} crashed: {type(e).__name__}: {e}')
        print('Run the same command with -d to get the full traceback,')
        print('and please report it: https://github.com/soxoj/maigret/issues/new')
        sys.exit(1)


if __name__ == "__main__":
    run()
