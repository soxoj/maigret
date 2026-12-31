"""
Database auto-update logic for maigret.

Checks a lightweight meta file to determine if a newer site database is available,
downloads it if compatible, and caches it locally in ~/.maigret/.
"""

import hashlib
import ipaddress
import json
import os
import os.path as path
import re
import socket
import tempfile
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urljoin, urlparse

import requests
from colorama import Fore, Style

from .__version__ import __version__

_use_color = True


def _print(prefix: str, color: str, msg: str) -> None:
    text = f"[{prefix}] {msg}"
    print(Style.BRIGHT + color + text + Style.RESET_ALL if _use_color else text)


def _print_info(msg: str) -> None:
    _print("*", Fore.GREEN, msg)


def _print_success(msg: str) -> None:
    _print("+", Fore.GREEN, msg)


def _print_warning(msg: str) -> None:
    _print("!", Fore.YELLOW, msg)


DEFAULT_META_URL = (
    "https://raw.githubusercontent.com/soxoj/maigret/main/maigret/resources/db_meta.json"
)
DEFAULT_CHECK_INTERVAL_HOURS = 24
MAIGRET_HOME = path.expanduser("~/.maigret")
CACHED_DB_PATH = path.join(MAIGRET_HOME, "data.json")
STATE_PATH = path.join(MAIGRET_HOME, "autoupdate_state.json")
BUNDLED_DB_PATH = path.join(path.dirname(path.realpath(__file__)), "resources", "data.json")


def _parse_version(version_str: str) -> tuple:
    """Parse a version string like '0.5.0' into a comparable tuple (0, 5, 0).

    A leading "v" and a pre-release or dev suffix ("0.7.0rc1", "0.7.0.dev1")
    are ignored, and the result has at least three parts so "1.0" equals
    "1.0.0". An unreadable string gives (0, 0, 0).
    """
    try:
        text = version_str.strip().lower().lstrip("v")
        parts = []
        for piece in text.split("."):
            match = re.match(r"\d+", piece)
            if not match:
                break
            parts.append(int(match.group()))
            if match.end() != len(piece):
                break
    except AttributeError:
        return (0, 0, 0)
    if not parts:
        return (0, 0, 0)
    return tuple(parts) + (0,) * (3 - len(parts))


def _ensure_maigret_home() -> None:
    os.makedirs(MAIGRET_HOME, exist_ok=True)


def _load_state() -> dict:
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            state = json.load(f)
            return state if isinstance(state, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError, OSError):
        return {}


def _save_state(state: dict) -> None:
    _ensure_maigret_home()
    tmp_path = STATE_PATH + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, STATE_PATH)
    except OSError:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def _needs_check(state: dict, interval_hours: int) -> bool:
    last_check = state.get("last_check_at")
    if not last_check:
        return True
    try:
        last_dt = datetime.fromisoformat(last_check.replace("Z", "+00:00"))
        elapsed = (datetime.now(timezone.utc) - last_dt).total_seconds() / 3600
        return elapsed >= interval_hours
    except (ValueError, TypeError):
        return True


def _proxies(proxy: Optional[str]) -> Optional[dict]:
    """Build the requests proxy mapping for --proxy, or None when it is unset.

    None keeps the previous behavior of letting requests read HTTP_PROXY /
    HTTPS_PROXY from the environment. A mapping always wins over those, so an
    explicit --proxy cannot be bypassed by NO_PROXY.

    When the proxy is unreachable requests raises, the caller reports the
    update as failed and keeps the local database. There is deliberately no
    fallback to a direct request: that would leak the real IP on exactly the
    path the proxy was meant to cover.
    """
    if not proxy:
        return None

    # Imported here, not at module level: checking imports activation, which
    # imports this module, so a top-level import would close the cycle.
    from .checking import REQUESTS_TRANSPORT, normalize_proxy_scheme

    normalized = normalize_proxy_scheme(proxy, REQUESTS_TRANSPORT)
    return {"http": normalized, "https": normalized}


_MAX_REDIRECTS = 5
_REDIRECT_STATUSES = (301, 302, 303, 307, 308)


def _is_public_ip(addr: str) -> bool:
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


def _validate_update_url(url: str) -> Optional[str]:
    """Return an error reason if url is not a safe public HTTPS URL, else None."""
    if not isinstance(url, str) or not url.strip():
        return "empty URL"
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() != "https":
        return f"disallowed scheme {parsed.scheme!r}; only https is allowed"
    host = parsed.hostname
    if not host:
        return "missing host"
    host_lower = host.lower().rstrip(".")
    if host_lower == "localhost" or host_lower.endswith(".localhost"):
        return f"non-public host {host!r}"
    try:
        ipaddress.ip_address(host)
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, None)
        except (socket.gaierror, UnicodeError, ValueError):
            # Hostname did not resolve locally (e.g. offline/mocked tests or
            # remote DNS via socks5h proxy); requests will still fail if it
            # truly does not exist.
            return None
        if not infos:
            return f"host {host!r} resolved to no addresses"
        for info in infos:
            if not _is_public_ip(info[4][0]):
                return f"host {host!r} resolves to non-public address {info[4][0]}"
        return None
    if not _is_public_ip(host):
        return f"non-public IP address {host}"
    return None


def _safe_get(
    url: str,
    timeout: int,
    proxies: Optional[dict],
) -> requests.Response:
    """Fetch url via HTTPS only, validating the target and every redirect hop."""
    current_url = url.strip() if isinstance(url, str) else url
    for _ in range(_MAX_REDIRECTS + 1):
        reason = _validate_update_url(current_url)
        if reason is not None:
            raise ValueError(f"Refused database update URL ({reason})")
        response = requests.get(
            current_url,
            timeout=timeout,
            proxies=proxies,
            allow_redirects=False,
        )
        if response.status_code in _REDIRECT_STATUSES:
            headers = getattr(response, "headers", None) or {}
            location = headers.get("Location") or headers.get("location")
            if not location:
                return response
            current_url = urljoin(current_url, location)
            continue
        return response
    raise ValueError(f"Too many redirects (>{_MAX_REDIRECTS}) while fetching database update URL")


def _fetch_meta(meta_url: str, timeout: int = 10, proxy: Optional[str] = None) -> Optional[dict]:
    try:
        response = _safe_get(meta_url, timeout=timeout, proxies=_proxies(proxy))
        if response.status_code == 200:
            meta = response.json()
            # a list or string from a broken mirror has no .get()
            if isinstance(meta, dict):
                return meta
    except ValueError as error:
        _print_warning(f"DB auto-update: {error}")
    except Exception:
        pass
    return None


def _is_version_compatible(meta: dict) -> bool:
    min_ver = meta.get("min_maigret_version", "0.0.0")
    return _parse_version(__version__) >= _parse_version(min_ver)


def _is_update_available(meta: dict, state: dict) -> bool:
    if not path.isfile(CACHED_DB_PATH):
        return True
    last_meta = state.get("last_meta")
    remote_date = meta.get("updated_at")
    cached_date = last_meta.get("updated_at") if isinstance(last_meta, dict) else None
    # a missing or non-text date counts as "" so the comparison cannot raise
    remote_date = remote_date if isinstance(remote_date, str) else ""
    cached_date = cached_date if isinstance(cached_date, str) else ""
    return remote_date > cached_date


def _download_and_verify(
    data_url: str,
    expected_sha256: str,
    timeout: int = 60,
    proxy: Optional[str] = None,
) -> Optional[str]:
    reason = _validate_update_url(data_url)
    if reason is not None:
        _print_warning(f"DB auto-update: Refused database update URL ({reason})")
        return None
    _ensure_maigret_home()
    tmp_fd, tmp_path = tempfile.mkstemp(dir=MAIGRET_HOME, suffix=".json")
    try:
        response = _safe_get(data_url, timeout=timeout, proxies=_proxies(proxy))
        if response.status_code != 200:
            return None

        content = response.content
        actual_sha256 = hashlib.sha256(content).hexdigest()
        if actual_sha256 != str(expected_sha256 or "").strip().lower():
            _print_warning("DB auto-update: SHA-256 mismatch, download rejected")
            return None

        # Validate JSON structure
        data = json.loads(content)
        if not all(k in data for k in ("sites", "engines", "tags")):
            _print_warning("DB auto-update: invalid database structure")
            return None

        pending = memoryview(content)
        while pending:
            written = os.write(tmp_fd, pending)
            if written <= 0:
                raise OSError("Database write made no progress")
            pending = pending[written:]
        os.close(tmp_fd)
        tmp_fd = None
        os.replace(tmp_path, CACHED_DB_PATH)
        return CACHED_DB_PATH
    except Exception as error:
        # The caller prints one generic "download failed" line for any None, so
        # the reason has to be said here or it is lost: a dropped connection, a
        # read-only MAIGRET_HOME and a full disk all looked the same, and the
        # user's only evidence was a database that never updated.
        _print_warning(
            f"DB auto-update: download failed: {type(error).__name__}: {error}"
        )
        return None
    finally:
        if tmp_fd is not None:
            os.close(tmp_fd)
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def _best_local() -> str:
    """Return cached DB if it exists and is valid, otherwise bundled."""
    if path.isfile(CACHED_DB_PATH):
        try:
            with open(CACHED_DB_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and "sites" in data:
                return CACHED_DB_PATH
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            pass
    return BUNDLED_DB_PATH


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def resolve_db_path(
    db_file_arg: str,
    no_autoupdate: bool = False,
    meta_url: str = DEFAULT_META_URL,
    check_interval_hours: int = DEFAULT_CHECK_INTERVAL_HOURS,
    color: bool = True,
    proxy: Optional[str] = None,
) -> str:
    """
    Determine which database file to use, potentially downloading an update.

    Returns the path to the database file that should be loaded.
    """
    global _use_color
    _use_color = color

    default_db_name = "resources/data.json"

    # User specified a custom DB — skip auto-update
    is_url = db_file_arg.startswith("http://") or db_file_arg.startswith("https://")
    is_default = db_file_arg == default_db_name
    if is_url:
        return db_file_arg
    if not is_default:
        # Try the path as-is (absolute or relative to cwd) first.
        if path.isfile(db_file_arg):
            return path.abspath(db_file_arg)
        # Fall back to legacy behavior: resolve relative to the maigret module dir.
        module_relative = path.join(path.dirname(path.realpath(__file__)), db_file_arg)
        if module_relative != db_file_arg and path.isfile(module_relative):
            return module_relative
        if module_relative != db_file_arg:
            raise FileNotFoundError(
                f"Custom database file not found: {db_file_arg!r} "
                f"(also tried {module_relative!r})"
            )
        raise FileNotFoundError(f"Custom database file not found: {db_file_arg!r}")

    # Auto-update disabled
    if no_autoupdate:
        return _best_local()

    # Check interval
    _ensure_maigret_home()
    state = _load_state()
    if not _needs_check(state, check_interval_hours):
        return _best_local()

    # Time to check
    _print_info("DB auto-update: checking for updates...")
    meta = _fetch_meta(meta_url, proxy=proxy)
    if meta is None:
        _print_warning("DB auto-update: could not reach update server, using local database")
        state["last_check_at"] = _now_iso()
        _save_state(state)
        return _best_local()

    # Version compatibility
    if not _is_version_compatible(meta):
        min_ver = meta.get("min_maigret_version", "?")
        _print_warning(
            f"DB auto-update: latest database requires maigret >= {min_ver}, "
            f"you have {__version__}. Please upgrade with: pip install -U maigret"
        )
        state["last_check_at"] = _now_iso()
        _save_state(state)
        return _best_local()

    # Check if update available
    if not _is_update_available(meta, state):
        sites_count = meta.get("sites_count", "?")
        _print_info(f"DB auto-update: database is up to date ({sites_count} sites)")
        state["last_check_at"] = _now_iso()
        state["last_meta"] = meta
        _save_state(state)
        return _best_local()

    # Download update
    new_count = meta.get("sites_count", "?")
    old_count = state.get("last_meta", {}).get("sites_count")
    if old_count:
        _print_info(f"DB auto-update: downloading updated database ({new_count} sites, was {old_count})...")
    else:
        _print_info(f"DB auto-update: downloading database ({new_count} sites)...")

    data_url = meta.get("data_url", "")
    expected_sha = meta.get("data_sha256", "")
    result = _download_and_verify(data_url, expected_sha, proxy=proxy)

    if result is None:
        # No last_check_at stamp: right after a merge the CDN can serve the new
        # meta with the old data for a few minutes, and a stamp would pin the
        # client to its old database for a whole check interval.
        _print_warning("DB auto-update: download failed, using local database")
        return _best_local()

    _print_success(f"DB auto-update: database updated successfully ({new_count} sites)")
    state["last_check_at"] = _now_iso()
    state["last_meta"] = meta
    state["cached_db_sha256"] = expected_sha
    _save_state(state)
    return CACHED_DB_PATH


def force_update(
    meta_url: str = DEFAULT_META_URL,
    color: bool = True,
    proxy: Optional[str] = None,
) -> bool:
    """
    Force check for database updates and download if available.

    Returns True if database was updated, False otherwise.
    """
    global _use_color
    _use_color = color

    _ensure_maigret_home()

    _print_info("DB update: checking for updates...")
    meta = _fetch_meta(meta_url, proxy=proxy)
    if meta is None:
        _print_warning("DB update: could not reach update server")
        return False

    if not _is_version_compatible(meta):
        min_ver = meta.get("min_maigret_version", "?")
        _print_warning(
            f"DB update: latest database requires maigret >= {min_ver}, "
            f"you have {__version__}. Please upgrade with: pip install -U maigret"
        )
        return False

    state = _load_state()
    new_count = meta.get("sites_count", "?")
    old_count = state.get("last_meta", {}).get("sites_count")

    if not _is_update_available(meta, state):
        _print_info(f"DB update: database is already up to date ({new_count} sites)")
        state["last_check_at"] = _now_iso()
        state["last_meta"] = meta
        _save_state(state)
        return False

    if old_count:
        _print_info(f"DB update: downloading updated database ({new_count} sites, was {old_count})...")
    else:
        _print_info(f"DB update: downloading database ({new_count} sites)...")

    data_url = meta.get("data_url", "")
    expected_sha = meta.get("data_sha256", "")
    result = _download_and_verify(data_url, expected_sha, proxy=proxy)

    if result is None:
        _print_warning("DB update: download failed")
        return False

    _print_success(f"DB update: database updated successfully ({new_count} sites)")
    state["last_check_at"] = _now_iso()
    state["last_meta"] = meta
    state["cached_db_sha256"] = expected_sha
    _save_state(state)
    return True
