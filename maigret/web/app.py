from flask import (
    Flask,
    render_template,
    request,
    send_from_directory,
    Response,
    flash,
    redirect,
    session,
    url_for,
)
from werkzeug.exceptions import NotFound
import logging
import os
import asyncio
import json
import math
from configparser import ConfigParser
import queue

import platformdirs
import secrets
import uuid
from urllib.parse import urlparse
from datetime import datetime
from threading import Thread
from typing import Any, Dict
import maigret
import maigret.settings
from maigret.checking import build_cloudflare_bypass_config
from maigret.result import MaigretCheckStatus
from maigret.sites import MaigretDatabase
from maigret.report import generate_report_context
from maigret.permutator import Permute
from maigret.utils import (
    decode_percent_username,
    has_dot_segment,
    report_filename_part,
)

app = Flask(__name__)
# Use environment variable for secret key, generate random one if not set
app.secret_key = os.getenv('FLASK_SECRET_KEY', os.urandom(24).hex())

# add background job tracking
background_jobs: Dict[str, Any] = {}
job_results = {}

# Live (streaming) scan jobs, keyed by job_id. Each entry:
#   {'queue': Queue, 'cancelled': bool, 'loop': event loop, 'task': asyncio task}
# ponytail: in-memory, single-process. Entries are dropped when their SSE stream
# ends; a stream that's never consumed lingers — fine for a local tool.
live_jobs: Dict[str, Any] = {}


class StreamNotify:
    """query_notify shim: pushes each per-site check into a queue as an SSE event.

    maigret's search loop calls update() once per finished site check, which is
    exactly the granularity we want to stream to the browser.
    """

    def __init__(self, event_queue, username):
        self.q = event_queue
        self.username = username
        self.total = 0
        self.checked = 0
        self.sites = {}
        # Per-site results collected so far, in the shape build_reports()
        # expects. If the scan gets cancelled mid-way (Stop button), this is
        # what's left to report on — otherwise every already-streamed
        # 'found' event is silently discarded because the search() task
        # never returns to hand back its own results dict.
        self.results = {}

    def set_total(self, total):
        self.total = total
        self.q.put({'type': 'start', 'username': self.username, 'total': total})

    def set_sites(self, sites):
        self.sites = sites

    def update(self, result, is_similar=False):
        self.checked += 1
        if not is_similar:
            entry = {'status': result, 'url_user': result.site_url_user}
            site = self.sites.get(result.site_name)
            if site is not None:
                entry['site'] = site
                entry['url_main'] = site.url_main
            self.results[result.site_name] = entry
        if result.status == MaigretCheckStatus.CLAIMED and not is_similar:
            ids = {
                k: v
                for k, v in (result.ids_data or {}).items()
                if k != '_extractor' and isinstance(v, (str, int, float))
            }
            self.q.put(
                {
                    'type': 'found',
                    'username': result.username or self.username,
                    'site': result.site_name,
                    'url': result.site_url_user,
                    'ids': ids,
                }
            )
        self.q.put(
            {
                'type': 'progress',
                'checked': self.checked,
                'total': self.total,
                'site': result.site_name,
            }
        )

    # No-op sinks for the rest of the notifier surface the search loop touches.
    def start(self, message=None, id_type="username"):
        pass

    def finish(self, message=None):
        pass

    def warning(self, *a, **k):
        pass

    def info(self, *a, **k):
        pass

    def success(self, *a, **k):
        pass

    def enrich(self, *a, **k):
        pass


# Configuration
app.config["MAIGRET_DB_FILE"] = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), 'resources', 'data.json'
)
app.config["COOKIES_FILE"] = "cookies.txt"
app.config["UPLOAD_FOLDER"] = 'uploads'
# Reports are written here and served with no authentication, so the directory
# has to belong to this user alone: a fixed path in the shared /tmp let another
# local user read every scan, and let them pre-create the path as a symlink.
def default_reports_folder():
    return os.path.join(platformdirs.user_data_dir("maigret"), "reports")


app.config["REPORTS_FOLDER"] = default_reports_folder()
app.config["SETTINGS_FILE"] = "web_settings.json"
# Set by the CLI from --proxy, --tor-proxy, --i2p-proxy (or their settings) and
# --cloudflare-bypass
app.config["PROXY_URL"] = None
app.config["TOR_PROXY_URL"] = None
app.config["I2P_PROXY_URL"] = None
app.config["CLOUDFLARE_BYPASS"] = False
app.config["DNS_RESOLVER"] = 'async'

# Search-wide defaults, editable from the Settings modal (base.html). Persisted
# to app.config["SETTINGS_FILE"] so they survive a process restart.
DEFAULT_SETTINGS = {
    'timeout': 10,
    'top_sites': 500,
    'tags': [],
    'excluded_tags': [],
    'site_list': [],
    'proxy': '',
    'tor_proxy': '',
    'i2p_proxy': '',
    'permute': False,
    'disable_recursive_search': False,
    'disable_extracting': False,
    'with_domains': False,
}


def _valid_saved_settings(saved, path):
    """Keep only the saved values that have the type the search code expects.

    The file is plain JSON that people edit by hand or an older version wrote.
    A string timeout reached int() inside every search ("Search failed" each
    time), a string tag list was iterated character by character as tags, and
    a stray unknown key leaked into the options. A value with a clear meaning
    is converted, a bad one falls back to its default and is logged; the rest
    of the file still applies.
    """
    def positive_int(v):
        # JSON has one number type: a hand-written 15.0 is fine, inf/nan/True are
        # not. A numeric string is what an older settings file wrote and main
        # accepted, so it is coerced rather than dropped. An int is checked as an
        # int: math.isfinite on a 400-digit value raises OverflowError.
        if isinstance(v, bool):
            return None
        if isinstance(v, int):
            return v if v >= 1 else None
        if isinstance(v, float):
            return int(v) if math.isfinite(v) and v >= 1 else None
        if isinstance(v, str):
            try:
                number = int(v)
            except ValueError:
                return None
            return number if number >= 1 else None
        return None

    def text_list(v):
        # A comma-separated string is what the settings form takes.
        if isinstance(v, str):
            v = v.split(',')
        if not isinstance(v, list):
            return None
        return [str(i).strip() for i in v if str(i).strip()]

    def switch(v):
        # true/false, 1/0, yes/no, on/off
        return ConfigParser.BOOLEAN_STATES.get(str(v).lower())

    def text(v):
        return v if isinstance(v, str) else None

    checks = {
        'timeout': positive_int,
        'top_sites': positive_int,
        'tags': text_list,
        'excluded_tags': text_list,
        'site_list': text_list,
        'proxy': text,
        'tor_proxy': text,
        'i2p_proxy': text,
        'permute': switch,
        'disable_recursive_search': switch,
        'disable_extracting': switch,
        'with_domains': switch,
    }
    # The default of these means "no limit" or "no proxy". Falling back to it
    # would search more sites than asked, or search without the proxy, so an
    # unusable value stays and the search fails the way it does without this check.
    restrictive = ('tags', 'excluded_tags', 'site_list', 'proxy', 'tor_proxy', 'i2p_proxy')
    valid = {}
    for key, value in saved.items():
        check = checks.get(key)
        if check is None:
            logging.error(f"Ignoring unknown setting {key!r} in {path}")
            continue
        checked = check(value)
        if checked is not None:
            valid[key] = checked
        elif key in restrictive and value:
            # No value in the message: a proxy can carry a password.
            logging.error(f"Setting {key!r} in {path} has an unusable value")
            valid[key] = value
        else:
            logging.error(f"Ignoring setting {key!r} in {path}: unexpected value {value!r}")
    return valid


def load_settings():
    settings = dict(DEFAULT_SETTINGS)
    path = app.config["SETTINGS_FILE"]
    if os.path.exists(path):
        try:
            with open(path, encoding='utf-8') as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                settings.update(_valid_saved_settings(saved, path))
            else:
                logging.error(f"Ignoring settings in {path}: expected a JSON object")
        except (json.JSONDecodeError, OSError) as e:
            logging.error(f"Failed to load settings from {path}: {e}")
    return settings


def save_settings(settings):
    with open(app.config["SETTINGS_FILE"], 'w', encoding='utf-8') as f:
        json.dump(settings, f, indent=2)


def parse_settings_form(form):
    # The form asks for at least 1; a hand-made POST can send anything.
    try:
        timeout = int(form.get('timeout'))
    except (TypeError, ValueError):
        timeout = DEFAULT_SETTINGS['timeout']
    if timeout < 1:
        timeout = DEFAULT_SETTINGS['timeout']

    try:
        top_sites = int(form.get('top_sites'))
    except (TypeError, ValueError):
        top_sites = DEFAULT_SETTINGS['top_sites']
    if top_sites < 1:
        top_sites = DEFAULT_SETTINGS['top_sites']

    return {
        'timeout': timeout,
        'top_sites': top_sites,
        'tags': form.getlist('tags'),
        'excluded_tags': form.getlist('excluded_tags'),
        'site_list': [s.strip() for s in form.get('site', '').split(',') if s.strip()],
        'proxy': form.get('proxy', '').strip(),
        'tor_proxy': form.get('tor_proxy', '').strip(),
        'i2p_proxy': form.get('i2p_proxy', '').strip(),
        'permute': 'permute' in form,
        'disable_recursive_search': 'disable_recursive_search' in form,
        'disable_extracting': 'disable_extracting' in form,
        'with_domains': 'with_domains' in form,
    }


def get_csrf_token():
    token = session.get('csrf_token')
    if not token:
        token = secrets.token_urlsafe(32)
        session['csrf_token'] = token
    return token


@app.before_request
def check_password():
    """Ask for MAIGRET_WEB_PASSWORD, when it is set, on every page."""
    password = os.getenv('MAIGRET_WEB_PASSWORD')
    if not password:
        return None
    sent = request.authorization.password if request.authorization else None
    if sent and secrets.compare_digest(sent.encode(), password.encode()):
        return None
    return Response(
        'Password required',
        401,
        {'WWW-Authenticate': 'Basic realm="Maigret", charset="UTF-8"'},
    )


@app.before_request
def check_csrf_token():
    if request.method != 'POST':
        return None
    expected = session.get('csrf_token')
    sent = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token')
    # compare_digest raises TypeError on a str with non-ASCII characters, which
    # turned a bad token into a 500 instead of the 400 below. Compare bytes.
    if (
        not expected
        or not sent
        or not secrets.compare_digest(expected.encode(), sent.encode())
    ):
        return {'error': 'Missing or invalid CSRF token'}, 400
    return None


@app.context_processor
def inject_settings():
    return {'web_settings': load_settings(), 'csrf_token': get_csrf_token()}


def setup_logger(log_level, name):
    logger = logging.getLogger(name)
    logger.setLevel(log_level)
    return logger


async def maigret_search(username, options, query_notify=None):
    logger = setup_logger(logging.WARNING, 'maigret')
    try:
        settings = maigret.settings.Settings()
        settings.load()
        cf_bypass_config = build_cloudflare_bypass_config(
            settings, force_enable=app.config["CLOUDFLARE_BYPASS"]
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

        db = MaigretDatabase().load_from_path(app.config["MAIGRET_DB_FILE"])

        top_sites = int(options.get('top_sites') or 500)
        if options.get('all_sites'):
            top_sites = 999999999  # effectively all

        tags = options.get('tags', [])
        excluded_tags = options.get('excluded_tags', [])
        site_list = options.get('site_list', [])
        logger.info(f"Filtering sites by tags: {tags}, excluded: {excluded_tags}")

        sites = db.ranked_sites_dict(
            top=top_sites,
            tags=tags,
            excluded_tags=excluded_tags,
            names=site_list,
            disabled=False,
            id_type='username',
        )

        logger.info(f"Found {len(sites)} sites matching the tag criteria")

        if query_notify is not None and hasattr(query_notify, 'set_total'):
            query_notify.set_total(len(sites))
        if query_notify is not None and hasattr(query_notify, 'set_sites'):
            query_notify.set_sites(sites)

        results = await maigret.search(
            username=username,
            site_dict=sites,
            timeout=int(options.get('timeout', 30)),
            logger=logger,
            id_type='username',
            query_notify=query_notify,
            no_progressbar=bool(query_notify),
            cookies=app.config["COOKIES_FILE"] if options.get('use_cookies') else None,
            is_parsing_enabled=(not options.get('disable_extracting', False)),
            recursive_search_enabled=(
                not options.get('disable_recursive_search', False)
            ),
            check_domains=options.get('with_domains', False),
            proxy=options.get('proxy', None),
            tor_proxy=options.get('tor_proxy', None),
            i2p_proxy=options.get('i2p_proxy', None),
            cloudflare_bypass=cf_bypass_config,
            dns_resolver=app.config.get("DNS_RESOLVER", 'async'),
        )
        return results
    except Exception as e:
        logger.error(f"Error during search: {str(e)}")
        raise


async def search_multiple_usernames(usernames, options):
    usernames = list(usernames)

    # The settings modal exposes a Permute checkbox (settings.permute, read into
    # options['permute']), but nothing consumed it: permutation is implemented in
    # the CLI entry point, and the web app calls maigret.search() directly,
    # bypassing that code. Expand the list the same way the CLI does.
    if options.get('permute') and len(usernames) > 1:
        variants = Permute({u: 'username' for u in usernames}).gather(method='strict')
        usernames = [u for u in variants if u not in usernames] + usernames

    results = []
    first_error = None
    for username in usernames:
        try:
            search_results = await maigret_search(username.strip(), options)
            results.append((username.strip(), 'username', search_results))
        except Exception as e:
            logging.error(f"Error searching username {username}: {str(e)}")
            if first_error is None:
                first_error = e
    if first_error is not None and not results:
        # Every search failed: report the failure instead of an empty, "completed" result page.
        raise first_error
    return results


def ensure_reports_folder() -> str:
    """Create the reports directory owner-only and return its path.

    The directory is created 0700 and re-tightened if it already exists with a
    looser mode, so reports stay readable by this user alone even when an older
    run created the path under a shared location.
    """
    folder = app.config["REPORTS_FOLDER"]
    os.makedirs(folder, mode=0o700, exist_ok=True)
    try:
        os.chmod(folder, 0o700)
    except OSError:
        # Not ours to change (or a filesystem without modes): the app can still
        # write there, it just cannot promise the mode.
        pass
    return folder


def sanitize_username_for_path(username: str) -> str:
    """Remove path separators and dangerous components from username for safe file path usage."""
    # Same rule as the CLI reports: separators, control characters and the
    # characters Windows forbids become "_", and over-long names are cut
    sanitized = report_filename_part(username)
    # Remove . and .. components
    sanitized = sanitized.strip('.')
    # If empty after sanitization, use a fallback
    return sanitized or '_'


def build_reports(general_results, usernames, session_key, proxy=None):
    """Write per-username CSV/JSON/PDF/HTML reports + combined graph to disk.

    Shared by the background /search job and the live SSE /api/scan job, so
    both flows land on the same results.html (report buttons + profile list).
    """
    reports_root = ensure_reports_folder()
    session_folder = os.path.join(reports_root, f"search_{session_key}")
    os.makedirs(session_folder, exist_ok=True)

    graph_path = os.path.join(session_folder, "combined_graph.html")
    maigret.report.save_graph_report(
        graph_path,
        general_results,
        MaigretDatabase().load_from_path(app.config["MAIGRET_DB_FILE"]),
    )

    individual_reports = []
    found_count = 0
    used_filenames = set()
    for username, id_type, results in general_results:
        safe_username = sanitize_username_for_path(username)
        # Sanitization is not injective. Keep every result downloadable, even
        # on case-insensitive filesystems, rather than overwriting earlier files.
        filename_stem = safe_username
        suffix = 2
        while filename_stem.casefold() in used_filenames:
            filename_stem = f"{safe_username}_{suffix}"
            suffix += 1
        used_filenames.add(filename_stem.casefold())
        report_base = os.path.join(session_folder, f"report_{filename_stem}")

        csv_path = f"{report_base}.csv"
        json_path = f"{report_base}.json"
        pdf_path = f"{report_base}.pdf"
        html_path = f"{report_base}.html"

        # Only this username's results: the context feeds the per-username
        # HTML/PDF report, so passing every result made each report show the
        # other usernames' hits as well.
        context = generate_report_context([(username, id_type, results)])

        maigret.report.save_csv_report(csv_path, username, results)
        maigret.report.save_json_report(
            json_path, username, results, report_type='ndjson'
        )
        pdf_error = None
        try:
            maigret.report.save_pdf_report(pdf_path, context, proxy=proxy)
        except maigret.report.PdfSupportUnavailable as exc:
            # PDF is optional; keep the other completed reports usable.
            logging.warning("PDF report unavailable for %s: %s", username, exc)
            pdf_error = str(exc)
        maigret.report.save_html_report(html_path, context)

        claimed_profiles = []
        for site_name, site_data in results.items():
            if (
                site_data.get('status')
                and site_data['status'].status == MaigretCheckStatus.CLAIMED
                and not site_data.get('is_similar')
            ):
                claimed_profiles.append(
                    {
                        'site_name': site_name,
                        'url': site_data.get('url_user', ''),
                        'tags': (
                            site_data.get('status').tags
                            if site_data.get('status')
                            else []
                        ),
                    }
                )

        found_count += len(claimed_profiles)
        individual_reports.append(
            {
                'username': username,
                # Used in download links, so always '/' and not os.path.join
                'csv_file': f"search_{session_key}/report_{filename_stem}.csv",
                'json_file': f"search_{session_key}/report_{filename_stem}.json",
                'pdf_file': (
                    f"search_{session_key}/report_{filename_stem}.pdf"
                    if pdf_error is None
                    else None
                ),
                'pdf_error': pdf_error,
                'html_file': f"search_{session_key}/report_{filename_stem}.html",
                'claimed_profiles': claimed_profiles,
            }
        )

    return {
        'status': 'completed',
        'session_folder': f"search_{session_key}",
        'graph_file': f"search_{session_key}/combined_graph.html",
        'usernames': usernames,
        'individual_reports': individual_reports,
        'found_count': found_count,
    }


def process_search_task(usernames, options, timestamp):
    started_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        general_results = loop.run_until_complete(
            search_multiple_usernames(usernames, options)
        )
        job_results[timestamp] = build_reports(
            general_results, usernames, timestamp, proxy=options.get('proxy')
        )

    except Exception as e:
        logging.error(f"Error in search task for timestamp {timestamp}: {str(e)}")
        job_results[timestamp] = {
            'status': 'failed',
            'error': str(e),
            'usernames': usernames,
        }
    finally:
        # Every search job runs in its own thread with its own loop; without
        # closing it each completed search leaks one event loop for the life
        # of the process. The live-SSE path (run_stream_job) already closes.
        loop.close()
        job_results[timestamp]['started_at'] = started_at
        background_jobs[timestamp]['completed'] = True


def parse_usernames(form):
    usernames_input = form.get('usernames', '').strip()
    usernames = [
        decode_percent_username(u.strip())
        for u in usernames_input.replace(',', ' ').split()
        if u.strip()
    ]
    # A name with a "." or ".." segment is resolved as a path step by the HTTP
    # client, so the request would leave the site's profile path; no account is
    # named that, so it is dropped before the scan. The %-decode above runs
    # first, so a pasted "%2E%2E" is caught here too.
    usernames = [u for u in usernames if not has_dot_segment(u)]
    # the same name twice would be searched twice and listed twice in the results
    return list(dict.fromkeys(usernames))


def parse_search_options(form):
    settings = load_settings()
    return {
        'top_sites': settings['top_sites'],
        'timeout': settings['timeout'],
        'use_cookies': 'use_cookies' in form,
        'all_sites': form.get('mode') == 'full',
        'disable_recursive_search': settings['disable_recursive_search'],
        'disable_extracting': settings['disable_extracting'],
        'with_domains': settings['with_domains'],
        # Proxies saved in the web settings win over the command line ones
        'proxy': settings['proxy'] or app.config["PROXY_URL"] or None,
        'tor_proxy': settings['tor_proxy'] or app.config["TOR_PROXY_URL"] or None,
        'i2p_proxy': settings['i2p_proxy'] or app.config["I2P_PROXY_URL"] or None,
        'permute': settings['permute'],
        'tags': settings['tags'],
        'excluded_tags': settings['excluded_tags'],
        'site_list': settings['site_list'],
    }


async def _stream_search(job, usernames, options):
    q = job['queue']
    general_results = []
    # The Permute setting applies to the live scan too (the default flow from
    # the main page), not only to the classic /search job.
    if options.get('permute') and len(usernames) > 1:
        variants = Permute({u: 'username' for u in usernames}).gather(method='strict')
        usernames = list(usernames) + [u for u in variants if u not in usernames]
    for username in usernames:
        if job['cancelled']:
            break
        notify = StreamNotify(q, username.strip())
        task = asyncio.ensure_future(
            maigret_search(username.strip(), options, query_notify=notify)
        )
        job['task'] = task
        try:
            results = await task
            general_results.append((username.strip(), 'username', results))
        except asyncio.CancelledError:
            # The task never got to return its own results dict, but every
            # site checked before cancellation already streamed a 'found' /
            # 'progress' event and was captured by the notifier — report on
            # that instead of throwing it away.
            if notify.results:
                general_results.append((username.strip(), 'username', notify.results))
            q.put({'type': 'stopped', 'username': username.strip()})
            break
        except Exception as e:
            if notify.results:
                general_results.append((username.strip(), 'username', notify.results))
            q.put({'type': 'error', 'message': str(e), 'username': username.strip()})
    return general_results


def run_stream_job(job_id, usernames, options):
    started_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    job = live_jobs[job_id]
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    job['loop'] = loop
    general_results = []
    try:
        general_results = loop.run_until_complete(
            _stream_search(job, usernames, options)
        )
    except Exception as e:
        job['queue'].put({'type': 'error', 'message': str(e)})
    finally:
        loop.close()

    # Same report files + results page as the classic /search flow, so the
    # live graph is a progress view, not a replacement for the report.
    done_event = {'type': 'done'}
    if general_results:
        try:
            job_results[job_id] = build_reports(
                general_results, usernames, job_id, proxy=options.get('proxy')
            )
            job_results[job_id]['started_at'] = started_at
            done_event['redirect'] = f"/results/search_{job_id}"
        except Exception as e:
            logging.error(f"Error building reports for live scan {job_id}: {str(e)}")
            # The browser is told the scan is done either way, so without this
            # a failed report build read as "Completed — nothing to analyze"
            # and the results were gone with only a server-side log line.
            done_event['error'] = str(e)
    job['done_event'] = done_event
    job['queue'].put(done_event)
    if job.get('stream_disconnected'):
        live_jobs.pop(job_id, None)


def start_live_job(usernames, options):
    job_id = uuid.uuid4().hex
    live_jobs[job_id] = {
        'queue': queue.Queue(),
        'cancelled': False,
        'loop': None,
        'task': None,
    }
    Thread(target=run_stream_job, args=(job_id, usernames, options)).start()
    return job_id


@app.route('/api/scan', methods=['POST'])
def scan_start():
    usernames = parse_usernames(request.form)
    if not usernames:
        return {'error': 'At least one username is required'}, 400

    options = parse_search_options(request.form)
    job_id = start_live_job(usernames, options)
    return {'job_id': job_id}


@app.route('/api/scan/<job_id>/stream')
def scan_stream(job_id):
    job = live_jobs.get(job_id)
    if not job:
        result = job_results.get(job_id)
        if result and result.get('status') == 'completed':
            # The worker may have finished while the browser was disconnected.
            event = {
                'type': 'done',
                'redirect': f"/results/{result['session_folder']}",
            }
            return Response(
                f"data: {json.dumps(event)}\n\n", mimetype='text/event-stream'
            )
        return "Unknown job", 404

    def gen():
        job['stream_disconnected'] = False
        try:
            while True:
                try:
                    event = job['queue'].get(timeout=1)
                except queue.Empty:
                    # An older connection may have consumed the terminal event
                    # just before noticing that its browser went away.
                    event = job.get('done_event')
                    if event is None:
                        continue
                yield f"data: {json.dumps(event)}\n\n"
                if event.get('type') == 'done':
                    break
        finally:
            # A disconnected browser must not orphan a still-running scan.
            # The worker retires detached jobs once its terminal event is queued.
            job['stream_disconnected'] = True
            if job.get('done_event'):
                live_jobs.pop(job_id, None)

    return Response(gen(), mimetype='text/event-stream')


@app.route('/api/scan/<job_id>/stop', methods=['POST'])
def scan_stop(job_id):
    job = live_jobs.get(job_id)
    if not job:
        return {'error': 'unknown job'}, 404

    job['cancelled'] = True
    loop = job.get('loop')
    task = job.get('task')
    # The worker closes its loop as soon as the last check returns and only
    # then builds the reports, so a Stop click during report building reached
    # a closed loop and answered 500 instead of acknowledging. Cancel only
    # what is still running, and treat a loop that closes in between as done.
    if loop and task and not task.done():
        try:
            loop.call_soon_threadsafe(task.cancel)
        except RuntimeError:
            pass
    return {'ok': True}


@app.route('/')
def index():
    # Without the file a search that asks for cookies fails, so do not offer it
    has_cookies_file = os.path.isfile(app.config["COOKIES_FILE"])
    return render_template('index.html', has_cookies_file=has_cookies_file)


@app.route('/api/sites')
def api_sites():
    """Site names/URLs for the Filters site-picker datalist, fetched lazily
    from the Settings modal instead of loading the DB on every page render."""
    db = MaigretDatabase().load_from_path(app.config["MAIGRET_DB_FILE"])
    # A set: with 18k sites a list membership test made this endpoint
    # quadratic and took several seconds.
    site_options = set()
    for site in db.sites:
        site_options.add(site.name)
        if site.url_main:
            site_options.add(site.url_main)
    return {'sites': sorted(site_options)}


@app.route('/settings', methods=['POST'])
def settings_update():
    save_settings(parse_settings_form(request.form))
    flash('Settings saved.', 'success')
    referrer = (request.referrer or '').replace('\\', '/')
    parsed_referrer = urlparse(referrer)
    same_site_path = (
        not parsed_referrer.scheme
        and not parsed_referrer.netloc
        and referrer.startswith('/')
        and not referrer.startswith('//')
    )
    if same_site_path or (
        parsed_referrer.scheme in ('http', 'https')
        and parsed_referrer.netloc == request.host
    ):
        return redirect(referrer)
    return redirect(url_for('index'))


@app.route('/history')
def history():
    entries = sorted(
        job_results.values(), key=lambda r: r.get('started_at', ''), reverse=True
    )
    return render_template('history.html', entries=entries)


@app.route('/live', methods=['POST'])
def live_start():
    usernames = parse_usernames(request.form)
    if not usernames:
        flash('At least one username is required', 'danger')
        return redirect(url_for('index'))

    options = parse_search_options(request.form)
    job_id = start_live_job(usernames, options)
    return redirect(url_for('live_results', job_id=job_id))


@app.route('/live/<job_id>')
def live_results(job_id):
    result = job_results.get(job_id)
    if job_id not in live_jobs and not result:
        flash('Unknown or expired scan session.', 'danger')
        return redirect(url_for('index'))

    done_redirect = None
    if result and result.get('status') == 'completed':
        done_redirect = url_for('results', session_id=result['session_folder'])

    return render_template('live.html', job_id=job_id, done_redirect=done_redirect)


# Modified search route
@app.route('/search', methods=['POST'])
def search():
    usernames = parse_usernames(request.form)
    if not usernames:
        flash('At least one username is required', 'danger')
        return redirect(url_for('index'))

    # Use a unique key even when searches start in the same clock tick.
    timestamp = uuid.uuid4().hex

    options = parse_search_options(request.form)
    logging.info(
        f"Starting search for usernames: {usernames} with tags: {options['tags']}, "
        f"excluded: {options['excluded_tags']}"
    )

    # Start background job
    background_jobs[timestamp] = {
        'completed': False,
        'thread': Thread(
            target=process_search_task, args=(usernames, options, timestamp)
        ),
    }
    background_jobs[timestamp]['thread'].start()  # type: ignore[union-attr]

    return redirect(url_for('status', timestamp=timestamp))


@app.route('/status/<timestamp>')
def status(timestamp):
    logging.info(f"Status check for timestamp: {timestamp}")

    # Validate timestamp
    if timestamp not in background_jobs:
        flash('Invalid search session.', 'danger')
        logging.error(f"Invalid search session: {timestamp}")
        return redirect(url_for('index'))

    # Check if job is completed
    if background_jobs[timestamp]['completed']:
        result = job_results.get(timestamp)
        if not result:
            flash('No results found for this search session.', 'warning')
            logging.error(f"No results found for completed session: {timestamp}")
            return redirect(url_for('index'))

        if result['status'] == 'completed':
            # Note: use the session_folder from the results to redirect
            return redirect(url_for('results', session_id=result['session_folder']))
        else:
            error_msg = result.get('error', 'Unknown error occurred.')
            flash(f'Search failed: {error_msg}', 'danger')
            logging.error(f"Search failed for session {timestamp}: {error_msg}")
            return redirect(url_for('index'))

    # If job is still running, show a status page
    return render_template('status.html', timestamp=timestamp)


@app.route('/results/<session_id>')
def results(session_id):
    # Find completed results that match this session_folder
    result_data = next(
        (
            r
            for r in job_results.values()
            if r.get('status') == 'completed' and r['session_folder'] == session_id
        ),
        None,
    )

    if not result_data:
        flash('No results found for this session ID.', 'danger')
        logging.error(f"Results for session {session_id} not found in job_results.")
        return redirect(url_for('index'))

    return render_template(
        'results.html',
        usernames=result_data['usernames'],
        graph_file=result_data['graph_file'],
        individual_reports=result_data['individual_reports'],
        timestamp=session_id.replace('search_', ''),
    )


@app.route('/reports/<path:filename>')
def download_report(filename):
    reports_root = ensure_reports_folder()
    try:
        return send_from_directory(reports_root, filename)
    except NotFound:
        return "File not found", 404
    except Exception as e:
        logging.error(f"Error serving file {filename}: {str(e)}")
        return "File not found", 404


if __name__ == '__main__':
    # see main() in maigret.py
    os.environ['NETRC'] = os.devnull
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    )
    debug_mode = os.getenv('FLASK_DEBUG', 'False').lower() in ['true', '1', 't']

    # Host configuration: secure by default
    # Use 127.0.0.1 for local development, 0.0.0.0 only if explicitly set
    host = os.getenv('FLASK_HOST', '127.0.0.1')
    port = int(os.getenv('FLASK_PORT', '5000'))

    app.run(host=host, port=port, debug=debug_mode)
