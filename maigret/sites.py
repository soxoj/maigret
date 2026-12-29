# ****************************** -*-
"""Maigret Sites Information"""

import copy
import json
import os
import re
import logging
import sys
from typing import Optional, List, Dict, Any, Tuple

from .utils import CaseConverter, URLMatcher, decode_percent_username, is_country_tag

logger = logging.getLogger(__name__)


def _requests_proxies(proxy: Optional[str]) -> Optional[Dict[str, str]]:
    """Build the requests proxy mapping for --proxy, or None when it is unset.

    With PySocks, requests resolves hostnames locally for socks5:// and through
    the proxy only for socks5h://. Rewriting the scheme keeps the database
    host's DNS lookup inside the tunnel too, which is what --proxy promises.
    None leaves requests reading HTTP_PROXY / HTTPS_PROXY as before.
    """
    if not proxy:
        return None
    scheme, separator, remainder = proxy.partition('://')
    if separator and scheme.lower() == 'socks5':
        proxy = f'socks5h://{remainder}'
    return {'http': proxy, 'https': proxy}


MAX_PROFILE_URL_LENGTH = 2048


class MaigretEngine:
    site: Dict[str, Any] = {}

    def __init__(self, name, data):
        self.name = name
        self.__dict__.update(data)

    @property
    def json(self):
        return self.__dict__


CHECK_TYPES = ("status_code", "message", "response_url")

# Fields the checker reads as a list of strings.
LIST_FIELDS = ("tags", "presense_strs", "absence_strs", "protection", "mirrors")

# Either one substitutes the username into a site URL.
USERNAME_PLACEHOLDERS = ("{}", "{username}")

# Field names as they appear in data.json, for error messages people can act on.
FIELD_LABELS = {
    "url": "url",
    "url_main": "urlMain",
    "url_probe": "urlProbe",
    "tags": "tags",
    "presense_strs": "presenseStrs",
    "absence_strs": "absenceStrs",
    "protection": "protection",
    "mirrors": "mirrors",
    "alexa_rank": "alexaRank",
    "check_type": "checkType",
    "request_head_only": "requestHeadOnly",
    "regex_check": "regexCheck",
}


class SiteEntryError(ValueError):
    """A site entry cannot be used as written."""


class MaigretSite:
    # Fields that should not be serialized when converting site to JSON
    NOT_SERIALIZABLE_FIELDS = [
        "name",
        "engineData",
        "requestFuture",
        "detectedEngine",
        "engineObj",
        "stats",
        "urlRegexp",
        "statedFields",
        "unknownFields",
    ]

    # Username known to exist on the site
    username_claimed = ""
    # Username known to not exist on the site
    username_unclaimed = ""
    # Additional URL path component, e.g. /forum in https://example.com/forum/users/{username}
    url_subpath = ""
    # Main site URL (the main page)
    url_main = ""
    # Full URL pattern for username page, e.g. https://example.com/forum/users/{username}
    url = ""
    # Whether site is disabled. Not used by Maigret without --use-disabled argument
    disabled = False
    # Whether a positive result indicates accounts with similar usernames rather than exact matches
    similar_search = False
    # Whether to ignore 403 status codes
    ignore403 = False
    # Site category tags
    tags: List[str] = []

    # Type of identifier (username, gaia_id etc); see SUPPORTED_IDS in checking.py
    type = "username"
    # Forced response encoding, overriding a wrong/lying Content-Type charset
    encoding = None
    # Custom HTTP headers
    headers: Dict[str, str] = {}
    # Error message substrings
    errors: Dict[str, str] = {}
    # Site activation requirements
    activation: Dict[str, Any] = {}
    # Regular expression for username validation
    regex_check = None
    # URL to probe site status
    url_probe = None
    # Type of check to perform
    check_type = ""
    # HTTP request method (GET, POST, HEAD, etc.)
    request_method = ""
    # HTTP request payload (for POST, PUT, etc.)
    request_payload: Dict[str, Any] = {}
    # Whether to only send HEAD requests (GET by default)
    request_head_only = ""
    # GET parameters to include in requests
    get_params: Dict[str, Any] = {}

    # Substrings in HTML response that indicate profile exists
    presense_strs: List[str] = []
    # Substrings in HTML response that indicate profile doesn't exist
    absence_strs: List[str] = []
    # Site statistics
    stats: Dict[str, Any] = {}

    # Site engine name
    engine = None
    # Engine-specific configuration
    engine_data: Dict[str, Any] = {}
    # Engine instance
    engine_obj: Optional["MaigretEngine"] = None
    # Future for async requests
    request_future = None
    # Alexa traffic rank
    alexa_rank = None
    # Source (in case a site is a mirror of another site)
    source: Optional[str] = None

    # URL protocol (http/https)
    protocol = ''
    # Protection types detected on this site (e.g. ["tls_fingerprint", "ddos_guard"])
    protection: List[str] = []
    # Alternative hosts, one is picked at random when a check is retried
    mirrors: List[str] = []
    # Site fields this class does not declare, filled in at load time
    unknown_fields: List[str] = []

    def __init__(self, name, information):
        self.name = name
        self.url_subpath = ""
        self.stats = {}
        # Fields the class does not declare are still stored, but nothing ever
        # reads them: a typo like presenceStrs instead of presenseStrs silently
        # turns a check off. Keep them so get_db_stats can report the entry.
        self.unknown_fields: List[str] = []

        for k, v in information.items():
            field = CaseConverter.camel_to_snake(k)
            if not hasattr(MaigretSite, field):
                self.unknown_fields.append(k)
            self.__dict__[field] = v

        # What the entry stated for itself, as opposed to what this constructor
        # synthesises (`alexa_rank` below) or an engine supplies later. Used to
        # decide who wins when both name the same field.
        self.stated_fields = {
            CaseConverter.camel_to_snake(k) for k in information
        }

        # An entry on an engine gets its check type from the engine. Filling in
        # the default here would be saved as if the entry had chosen it, the
        # moment anyone writes the site without applying the engine first.
        if not self.check_type and not information.get("engine"):
            self.check_type = "status_code"

        if (self.alexa_rank is None) or (self.alexa_rank == 0):
            # We do not know the popularity, so make site go to bottom of list.
            self.alexa_rank = sys.maxsize

        self.update_detectors()

    def __str__(self):
        return f"{self.name} ({self.url_main})"

    def __is_equal_by_url_or_name(self, url_or_name_str: str):
        lower_url_or_name_str = url_or_name_str.strip().lower()
        if not lower_url_or_name_str:
            # "" is a substring of every url, so it used to equal every site
            return False
        lower_url = self.url.lower()
        lower_name = self.name.lower()
        lower_url_main = self.url_main.lower()

        return (
            lower_name == lower_url_or_name_str
            or (lower_url_main and lower_url_main == lower_url_or_name_str)
            or (lower_url_main and lower_url_main in lower_url_or_name_str)
            or (lower_url_main and lower_url_or_name_str in lower_url_main)
            or (lower_url and lower_url_or_name_str in lower_url)
        )

    def __eq__(self, other):
        if isinstance(other, MaigretSite):
            # Compare only relevant attributes, not internal state like request_future
            attrs_to_compare = [
                'name',
                'url_main',
                'url_subpath',
                'type',
                'headers',
                'errors',
                'activation',
                'regex_check',
                'url_probe',
                'check_type',
                'request_method',
                'request_payload',
                'request_head_only',
                'get_params',
                'presense_strs',
                'absence_strs',
                'stats',
                'engine',
                'engine_data',
                'alexa_rank',
                'source',
                'protocol',
            ]

            return all(
                getattr(self, attr) == getattr(other, attr) for attr in attrs_to_compare
            )
        elif isinstance(other, str):
            # Compare only by name (exactly) or url_main (partial similarity)
            return self.__is_equal_by_url_or_name(other)
        return False

    def update_detectors(self):
        # A null url is reported by validate(); building a regexp from it here
        # would raise a TypeError that names no site.
        if "url" in self.__dict__ and isinstance(self.url, str):
            url = self.url
            for group in ["urlMain", "urlSubpath"]:
                if group in url:
                    url = url.replace(
                        "{" + group + "}",
                        self.__dict__[CaseConverter.camel_to_snake(group)],
                    )

            try:
                self.url_regexp = URLMatcher.make_profile_url_regexp(
                    url, self.regex_check or ""
                )
            except re.error:
                # A regexp that does not compile is reported by validate(),
                # which names the site; raising here would end the whole load.
                pass

    def validate(self) -> None:
        """Reject an entry the checker would misuse instead of failing later.

        Each rule below guards a failure that used to surface somewhere the
        entry cannot be seen from: a null url crashed the URL regexp builder
        with a TypeError naming no site, a string alexaRank crashed the
        ranking sort with a comparison TypeError, a string presenseStrs made
        the check look for single characters and report a hit for nearly
        every page, and a misspelled checkType only failed once a scan
        reached that site.
        """

        def fail(field: str, problem: str) -> None:
            label = FIELD_LABELS.get(field, field)
            raise SiteEntryError(f"Site {self.name!r}: {label} {problem}")

        if not isinstance(self.url, str) or not self.url:
            fail("url", f"must be a non-empty string, got {self.url!r}")

        # An empty urlMain is tolerated elsewhere in this class; only a
        # non-string one breaks it.
        if not isinstance(self.url_main, str):
            fail("url_main", f"must be a string, got {self.url_main!r}")

        probe = self.url_probe
        if probe is not None and not isinstance(probe, str):
            fail("urlProbe", f"must be a string, got {probe!r}")

        # The username can travel in the URL, the probe URL or a POST payload;
        # Discord sends it in the payload of a fixed probe endpoint.
        carried = [self.url, probe or ""]
        if self.request_payload:
            carried.append(json.dumps(self.request_payload))
        carried += [str(value) for value in (self.get_params or {}).values()]
        if not any(p in text for text in carried for p in USERNAME_PLACEHOLDERS):
            fail(
                "url",
                "has no {} or {username} placeholder in the url, urlProbe or "
                "requestPayload, so every username would be checked against "
                "the same address",
            )

        for field in LIST_FIELDS:
            value = getattr(self, field)
            if not isinstance(value, list) or any(
                not isinstance(item, str) for item in value
            ):
                fail(field, f"must be a list of strings, got {value!r}")

        if not isinstance(self.alexa_rank, int) or isinstance(self.alexa_rank, bool):
            fail(
                "alexaRank",
                f"must be an integer, got {self.alexa_rank!r}; a string "
                "breaks the ranking sort",
            )

        if self.check_type not in CHECK_TYPES:
            fail(
                "checkType",
                f"must be one of {', '.join(CHECK_TYPES)}, got {self.check_type!r}",
            )

        if self.regex_check:
            try:
                re.compile(self.regex_check)
            except re.error as error:
                fail("regexCheck", f"is not a valid regular expression: {error}")

    def detect_username(self, url: str) -> Optional[str]:
        # A username regexp that allows '?' or '#' (``^[^\.]+$`` and the like)
        # would swallow a link's query or fragment into the username, so cut
        # them off first, unless the site's own URL template uses that part.
        if "#" not in self.url:
            url = url.split("#", 1)[0]
        if "?" not in self.url:
            url = url.split("?", 1)[0]
        # No profile link is this long.
        if len(url) > MAX_PROFILE_URL_LENGTH:
            return None
        if self.url_regexp:
            match_groups = self.url_regexp.match(url)
            if match_groups:
                if URLMatcher.USERNAME_GROUP in match_groups.re.groupindex:
                    return match_groups.group(URLMatcher.USERNAME_GROUP).rstrip("/")
                username = next(
                    (
                        group.rstrip("/")
                        for group in reversed(match_groups.groups())
                        if isinstance(group, str) and group
                    ),
                    None,
                )
                return username

        return None

    def extract_id_from_url(self, url: str) -> Optional[Tuple[str, str]]:
        """
        Extracts username from url.
        It's outdated, detects only a format of https://example.com/{username}
        """
        _id = self.detect_username(url)
        if _id is None:
            return None
        # Without a regexCheck a deeper path matches as well, so a link to a
        # post (/alice/my-track) would give the name "alice/my-track". Keep a
        # "/" only where it can belong to a name: in a query string, or on a
        # site that has such accounts (XShaker's "tube/lily89").
        is_in_path = "?" not in self.url.split("{username}", 1)[0]
        if "/" in _id and is_in_path and "/" not in self.username_claimed:
            return None
        _type = self.type
        if _type == "username":
            # A link on a profile page spells a non-ASCII name percent-encoded;
            # searched as is, it would be encoded again (#459). An escaped "/"
            # stays escaped: quote_username() keeps "/" as a path separator, so
            # the decoded name would lead to a different page.
            decoded = decode_percent_username(_id)
            if "/" not in decoded:
                _id = decoded

        return _id, _type

    @property
    def pretty_name(self):
        if self.source:
            return f"{self.name} [{self.source}]"
        return self.name

    def _is_redundant_json_value(self, attr: str, field: str, value: Any) -> bool:
        if (
            value is None
            or value == ""
            or (isinstance(value, (list, dict)) and not value)
        ):
            return True
        if (
            isinstance(value, int)
            and not isinstance(value, bool)
            and value == sys.maxsize
        ):
            return True
        if not hasattr(MaigretSite, attr):
            return False

        default = getattr(MaigretSite, attr)
        if not (type(value) is type(default) and value == default):
            return False

        # Keep an override (e.g. False or "username") when the engine sets a
        # different default for the same field.
        engine_site = self.engine_obj.site if self.engine_obj else {}
        if field in engine_site:
            engine_val = engine_site[field]
            return type(value) is type(engine_val) and value == engine_val
        return True

    @property
    def json(self):
        result = {}
        for k, v in self.__dict__.items():
            # convert to camelCase
            field = CaseConverter.snake_to_camel(k)
            if field in self.NOT_SERIALIZABLE_FIELDS:
                continue
            if self._is_redundant_json_value(k, field, v):
                continue
            result[field] = v

        return result

    @property
    def errors_dict(self) -> dict:
        errors: Dict[str, str] = {}
        if self.engine_obj:
            errors.update(self.engine_obj.site.get('errors', {}))
        errors.update(self.errors)
        return errors

    def get_url_template(self) -> str:
        url = URLMatcher.extract_main_part(self.url)
        if url.startswith("{username}"):
            url = "SUBDOMAIN"
        elif url == "":
            url = f"{self.url} ({self.engine or 'no engine'})"
        else:
            parts = url.split("/")
            url = "/" + "/".join(parts[1:])
        return url

    def update(self, updates: "dict") -> "MaigretSite":
        self.__dict__.update(updates)
        self.update_detectors()

        return self

    def update_from_engine(self, engine: MaigretEngine) -> "MaigretSite":
        engine_data = engine.site
        for k, v in engine_data.items():
            field = CaseConverter.camel_to_snake(k)
            if isinstance(v, dict):
                # update dicts like errors
                target = self.__dict__.setdefault(field, {})
                for item_key, item_value in v.items():
                    if item_key in target and target[item_key] != item_value:
                        logger.warning(
                            "Engine %s overrides %s.%s for site %s",
                            engine.name,
                            field,
                            item_key,
                            self.name,
                        )
                target.update(v)
            elif isinstance(v, list):
                self.__dict__[field] = self.__dict__.get(field, []) + v
            elif (
                field in getattr(self, "stated_fields", set())
                and self.__dict__.get(field) != v
            ):
                # The site said something different on purpose. An engine is a
                # template, so the entry wins - otherwise a hand-written
                # exception is not only ignored at runtime but deleted from
                # data.json by strip_engine_data on the next save.
                logger.warning(
                    "Site %s overrides engine %s field %s",
                    self.name,
                    engine.name,
                    field,
                )
            else:
                self.__dict__[field] = v

        self.engine_obj = engine
        self.update_detectors()

        return self

    def strip_engine_data(self) -> "MaigretSite":
        if not self.engine_obj:
            return self

        self_copy = copy.copy(self)
        self_copy.request_future = None
        self_copy.url_regexp = None
        self_copy = copy.deepcopy(self_copy)
        engine_data = self_copy.engine_obj and self_copy.engine_obj.site or {}
        site_data_keys = list(self_copy.__dict__.keys())

        for k in engine_data.keys():
            field = CaseConverter.camel_to_snake(k)
            is_exists = field in site_data_keys
            # remove dict keys
            if isinstance(engine_data[k], dict) and is_exists:
                for f in engine_data[k].keys():
                    if f in self_copy.__dict__[field]:
                        del self_copy.__dict__[field][f]
                continue
            # remove list items
            if isinstance(engine_data[k], list) and is_exists:
                for f in engine_data[k]:
                    if f in self_copy.__dict__[field]:
                        self_copy.__dict__[field].remove(f)
                continue
            if is_exists:
                if self_copy.__dict__[field] != engine_data[k]:
                    # A value the site set for itself is not engine data, and
                    # stripping it would silently drop it from the database.
                    continue
                del self_copy.__dict__[field]

        return self_copy


class MaigretDatabase:
    def __init__(self):
        self._tags: list = []
        self._sites: list = []
        self._engines: list = []
        # Entries that failed validation, kept exactly as the file had them so
        # a save writes them back instead of dropping them.
        self._unvalidated_sites: Dict[str, Any] = {}
        # Every entry name in the order the file listed them, skipped ones
        # included, so a save keeps the database in its original order. A dict
        # keeps that order and makes the membership test constant-time: a list
        # here made loading the 29k-site base about twice as slow.
        self._site_order: Dict[str, None] = {}

    @property
    def sites(self):
        return self._sites

    @property
    def sites_dict(self):
        return {site.name: site for site in self._sites}

    def has_site(self, site: MaigretSite):
        for s in self._sites:
            if site == s:
                return True
        return False

    def __contains__(self, site):
        return self.has_site(site)

    def ranked_sites_dict(
        self,
        reverse=False,
        top=sys.maxsize,
        tags=[],
        excluded_tags=[],
        names=[],
        disabled=True,
        id_type="username",
    ):
        """
        Ranking and filtering of the sites list

        When ``top`` is limited (not "all sites"), **mirrors** may be appended after
        the Alexa-ranked slice. A mirror is any filtered site with a non-empty
        ``source`` field equal to the name of a site that appears in the first
        ``top`` positions of a **parent ranking** that includes disabled sites.
        Thus mirrors such as third-party viewers (e.g. for Twitter or Instagram)
        are still scanned when their parent platform ranks highly, even if the
        official site is disabled and omitted from the main list.

        Args:
            reverse (bool, optional): Reverse the sorting order. Defaults to False.
            top (int, optional): Maximum number of sites to return. Defaults to sys.maxsize.
            tags (list, optional): List of tags to filter sites by (whitelist). Defaults to empty list.
            excluded_tags (list, optional): List of tags to exclude sites by (blacklist). Defaults to empty list.
            names (list, optional): List of site names (or urls, see MaigretSite.__eq__) to filter by. Defaults to empty list.
            disabled (bool, optional): Whether to include disabled sites. Defaults to True.
            id_type (str, optional): Type of identifier to filter by. Defaults to "username".

        Returns:
            dict: Dictionary of filtered and ranked sites (base top slice plus mirrors),
            with site names as keys and MaigretSite objects as values
        """
        normalized_names = [n.strip().lower() for n in names]
        normalized_tags = [t.strip().lower() for t in tags]
        normalized_excluded_tags = [t.strip().lower() for t in excluded_tags]

        is_name_ok = lambda x: x.name.lower() in normalized_names
        is_source_ok = lambda x: x.source and x.source.lower() in normalized_names
        is_engine_ok = (
            lambda x: isinstance(x.engine, str) and x.engine.lower() in normalized_tags
        )
        is_tags_ok = lambda x: set(map(str.lower, x.tags)).intersection(
            set(normalized_tags)
        )
        is_protocol_in_tags = lambda x: x.protocol and x.protocol in normalized_tags
        is_disabled_needed = lambda x: not x.disabled or (
            "disabled" in tags or disabled
        )
        is_id_type_ok = lambda x: x.type == id_type

        is_excluded_by_tag = lambda x: set(map(str.lower, x.tags)).intersection(
            set(normalized_excluded_tags)
        )
        is_excluded_by_engine = lambda x: (
            isinstance(x.engine, str) and x.engine.lower() in normalized_excluded_tags
        )
        is_excluded_by_protocol = lambda x: (
            x.protocol and x.protocol in normalized_excluded_tags
        )
        is_not_excluded = lambda x: not excluded_tags or not (
            is_excluded_by_tag(x)
            or is_excluded_by_engine(x)
            or is_excluded_by_protocol(x)
        )

        filter_tags_engines_fun = (
            lambda x: not tags
            or is_engine_ok(x)
            or is_tags_ok(x)
            or is_protocol_in_tags(x)
        )
        filter_names_fun = lambda x: not names or is_name_ok(x) or is_source_ok(x)

        filter_fun = (
            lambda x: filter_tags_engines_fun(x)
            and is_not_excluded(x)
            and filter_names_fun(x)
            and is_disabled_needed(x)
            and is_id_type_ok(x)
        )

        filtered_list = [s for s in self.sites if filter_fun(s)]

        sorted_list = sorted(
            filtered_list, key=lambda x: x.alexa_rank, reverse=reverse
        )[:top]

        # Mirrors: sites whose `source` matches a parent platform that ranks in the
        # top `top` by Alexa when disabled entries are included in the ranking pool
        # (so e.g. Instagram can be a parent for Picuki even if Instagram is disabled).
        if top < sys.maxsize and sorted_list:
            filter_fun_ranking_parents = (
                lambda x: filter_tags_engines_fun(x)
                and is_not_excluded(x)
                and filter_names_fun(x)
                and is_id_type_ok(x)
            )
            ranking_pool = [s for s in self.sites if filter_fun_ranking_parents(s)]
            sorted_parents = sorted(
                ranking_pool, key=lambda x: x.alexa_rank, reverse=reverse
            )[:top]
            parent_names_lower = {s.name.lower() for s in sorted_parents}
            base_names = {s.name for s in sorted_list}

            def is_mirror(s) -> bool:
                if not s.source or s.name in base_names:
                    return False
                return s.source.lower() in parent_names_lower

            mirrors = [s for s in filtered_list if is_mirror(s)]
            mirrors.sort(key=lambda x: (x.alexa_rank, x.name))
            sorted_list = list(sorted_list) + mirrors

        return {site.name: site for site in sorted_list}

    @property
    def engines(self):
        return self._engines

    @property
    def engines_dict(self):
        return {engine.name: engine for engine in self._engines}

    def update_site(self, site: MaigretSite) -> "MaigretDatabase":
        for i, s in enumerate(self._sites):
            if s.name == site.name:
                self._sites[i] = site
                return self

        self._sites.append(site)
        return self

    def save_to_file(self, filename: str) -> "MaigretDatabase":
        if '://' in filename:
            return self

        valid = {site.name: site.strip_engine_data().json for site in self._sites}

        # An entry that failed validation is written back unchanged: a typo in
        # a custom database must not delete the site on the next save.
        sites: Dict[str, Any] = {}
        for name in self._site_order:
            if name in valid:
                sites[name] = valid[name]
            elif name in self._unvalidated_sites:
                sites[name] = self._unvalidated_sites[name]
        for name, entry in valid.items():
            if name not in sites:
                sites[name] = entry

        db_data = {
            "sites": sites,
            "engines": {engine.name: engine.json for engine in self._engines},
            "tags": self._tags,
        }

        json_data = json.dumps(db_data, indent=4, ensure_ascii=False)

        # Write beside the target and swap it in, so an interrupted save can
        # not leave a truncated database behind.
        tmp_name = f"{filename}.tmp"
        try:
            # db_meta.json hashes these bytes, so the newlines must not depend
            # on the OS: text mode would write CRLF on Windows.
            with open(tmp_name, "w", encoding="utf-8", newline="\n") as f:
                f.write(json_data)
            os.replace(tmp_name, filename)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

        return self

    def load_from_json(self, json_data: dict) -> "MaigretDatabase":
        # Add all of site information from the json file to internal site list.
        if not isinstance(json_data, dict):
            raise ValueError("Problem parsing the database: the root must be an object.")

        site_data = json_data.get("sites", {})
        engines_data = json_data.get("engines", {})
        tags = json_data.get("tags", [])

        # Checked before anything is added, so a database of the wrong shape is
        # reported whole rather than half-loaded.
        for key, value, kind in (
            ("sites", site_data, dict),
            ("engines", engines_data, dict),
            ("tags", tags, list),
        ):
            if not isinstance(value, kind):
                raise ValueError(
                    f"Problem parsing the database: '{key}' must be "
                    f"{'an object' if kind is dict else 'a list'}."
                )

        for site_name, site_info in site_data.items():
            if not isinstance(site_info, dict):
                raise ValueError(
                    f"Problem parsing json content for site {site_name}: "
                    f"the entry must be an object."
                )
        for engine_name, engine_info in engines_data.items():
            if not isinstance(engine_info, dict):
                raise ValueError(
                    f"Problem parsing json content for engine {engine_name}: "
                    f"the entry must be an object."
                )

        self._tags += tags

        for engine_name in engines_data:
            self._engines.append(MaigretEngine(engine_name, engines_data[engine_name]))

        for site_name in site_data:
            self._site_order[site_name] = None

            try:
                maigret_site = MaigretSite(site_name, site_data[site_name])

                engine = site_data[site_name].get("engine")
                if engine:
                    maigret_site.update_from_engine(self.engines_dict[engine])

                # Checked after the engine fills in what the entry left out,
                # so an engine template is held to the same rules. A bad entry
                # is skipped and named rather than taking the whole database
                # with it: one broken site must not cost the other 28k.
                try:
                    maigret_site.validate()
                except SiteEntryError as error:
                    self._unvalidated_sites[site_name] = site_data[site_name]
                    # Printed rather than logged: the database is loaded before
                    # the log level is set, and a site that will not be checked
                    # has to be visible without --verbose.
                    print(f"Warning: skipping site {site_name}: {error}", file=sys.stderr)
                    continue

                self._sites.append(maigret_site)
            except KeyError as error:
                raise ValueError(
                    f"Problem parsing json content for site {site_name}: "
                    f"Missing attribute {str(error)}."
                )

        return self

    def load_from_str(self, db_str: "str") -> "MaigretDatabase":
        try:
            data = json.loads(db_str)
        except Exception as error:
            raise ValueError(
                f"Problem parsing json contents from str"
                f"'{db_str[:50]}'...:  {str(error)}."
            )

        return self.load_from_json(data)

    def load_from_path(
        self, path: str, proxy: Optional[str] = None
    ) -> "MaigretDatabase":
        if '://' in path:
            return self.load_from_http(path, proxy=proxy)
        else:
            return self.load_from_file(path)

    def load_from_http(
        self, url: str, proxy: Optional[str] = None, timeout: int = 60
    ) -> "MaigretDatabase":
        is_url_valid = url.startswith("http://") or url.startswith("https://")

        if not is_url_valid:
            raise FileNotFoundError(f"Invalid data file URL '{url}'.")

        import requests

        try:
            response = requests.get(
                url=url, proxies=_requests_proxies(proxy), timeout=timeout
            )
        except Exception as error:
            raise FileNotFoundError(
                f"Problem while attempting to access "
                f"data file URL '{url}':  "
                f"{str(error)}"
            )

        if response.status_code == 200:
            try:
                data = response.json()
            except Exception as error:
                raise ValueError(
                    f"Problem parsing json contents at " f"'{url}':  {str(error)}."
                )
        else:
            raise FileNotFoundError(
                f"Bad response while accessing " f"data file URL '{url}'."
            )

        return self.load_from_json(data)

    def load_from_file(self, filename: "str") -> "MaigretDatabase":
        try:
            with open(filename, "r", encoding="utf-8") as file:
                try:
                    data = json.load(file)
                except Exception as error:
                    raise ValueError(
                        f"Problem parsing json contents from "
                        f"file '{filename}':  {str(error)}."
                    )
        except FileNotFoundError as error:
            raise FileNotFoundError(
                f"Problem while attempting to access " f"data file '{filename}'."
            ) from error

        return self.load_from_json(data)

    def get_scan_stats(self, sites_dict):
        sites = sites_dict or self.sites_dict
        found_flags: Dict[str, int] = {}
        for _, s in sites.items():
            if "presense_flag" in s.stats:
                flag = s.stats["presense_flag"]
                found_flags[flag] = found_flags.get(flag, 0) + 1

        return found_flags

    def extract_ids_from_url(self, url: str) -> dict:
        results = {}
        for s in self._sites:
            result = s.extract_id_from_url(url)
            if not result:
                continue
            _id, _type = result
            results[_id] = _type
        return results

    @staticmethod
    def _percent(part: int, whole: int) -> float:
        """Percentage rounded for display; 0.0 when there is nothing to divide by.

        ``--stats`` must also work on an empty database (``total_count == 0``)
        and on one where every site is disabled (``enabled_count == 0``).
        """
        return round(100 * part / whole, 2) if whole else 0.0

    def get_db_stats(self, is_markdown=False):
        # Initialize counters
        sites_dict = self.sites_dict
        urls: Dict[str, int] = {}
        tags: Dict[str, int] = {}
        engine_total: Dict[str, int] = {}
        engine_enabled: Dict[str, int] = {}
        check_types: Dict[str, int] = {}
        countries: Dict[str, int] = {}
        protections: Dict[str, int] = {}
        unknown_fields: Dict[str, int] = {}
        disabled_count = 0
        message_checks_one_factor = 0
        message_checks_no_presence = 0
        status_checks = 0
        sites_without_country = 0
        sites_with_unknown_fields = 0

        # Collect statistics
        for site in sites_dict.values():
            # Count disabled sites
            if site.disabled:
                disabled_count += 1

            # Count URL types
            url_type = site.get_url_template()
            urls[url_type] = urls.get(url_type, 0) + 1

            # Count check types for enabled sites
            if not site.disabled:
                check_kind = site.check_type or '(none)'
                check_types[check_kind] = check_types.get(check_kind, 0) + 1
                if site.check_type == 'message':
                    if not (site.absence_strs and site.presense_strs):
                        message_checks_one_factor += 1
                elif site.check_type == 'status_code':
                    status_checks += 1

            # Count engines
            if site.engine:
                engine_total[site.engine] = engine_total.get(site.engine, 0) + 1
                if not site.disabled:
                    engine_enabled[site.engine] = engine_enabled.get(site.engine, 0) + 1

            # Count tags
            if not site.tags:
                tags["NO_TAGS"] = tags.get("NO_TAGS", 0) + 1
            for tag in filter(lambda x: not is_country_tag(x), site.tags):
                tags[tag] = tags.get(tag, 0) + 1

            # Count countries separately: they are filtered out of the tags above
            site_countries = [t for t in site.tags if is_country_tag(t)]
            if not site_countries:
                sites_without_country += 1
            for country in site_countries:
                countries[country] = countries.get(country, 0) + 1

            # A message check with no presence markers treats any page as a hit,
            # so such a site leans entirely on its absence strings
            if not site.disabled:
                if site.check_type == 'message' and not site.presense_strs:
                    message_checks_no_presence += 1
                for kind in site.protection or []:
                    protections[kind] = protections.get(kind, 0) + 1

            # Data quality: fields no code reads, usually a typo in the entry
            if site.unknown_fields:
                sites_with_unknown_fields += 1
                for field in site.unknown_fields:
                    unknown_fields[field] = unknown_fields.get(field, 0) + 1

        # Calculate percentages
        total_count = len(sites_dict)
        enabled_count = total_count - disabled_count
        enabled_perc = self._percent(enabled_count, total_count)
        checks_perc = self._percent(message_checks_one_factor, enabled_count)
        status_checks_perc = self._percent(status_checks, enabled_count)
        no_presence_perc = self._percent(message_checks_no_presence, enabled_count)
        protection_summary = ", ".join(
            f"{kind} {count}"
            for kind, count in sorted(protections.items(), key=lambda x: -x[1])
        )
        unknown_summary = ", ".join(
            f"{field} x{count}"
            for field, count in sorted(unknown_fields.items(), key=lambda x: -x[1])
        )

        # Sites with probing and activation (kinda special cases, let's watch them).
        # Probing is counted, not listed: the list has grown past readability.
        probing_count = 0
        site_with_activation = []
        for site in sites_dict.values():
            if site.url_probe:
                probing_count += 1
            if site.activation:
                site_with_activation.append(
                    f"{site.name}{' (disabled)' if site.disabled else ''}"
                )

        # Format output
        weak_checks = message_checks_one_factor + status_checks
        weak_perc = self._percent(weak_checks, enabled_count)
        check_type_summary = ", ".join(
            f"{kind} {count} ({self._percent(count, enabled_count)}%)"
            for kind, count in sorted(check_types.items(), key=lambda x: -x[1])
        )

        groups = [
            (
                "Coverage",
                [
                    ("Enabled sites", f"{enabled_count}/{total_count} = {enabled_perc}%"),
                    ("Check types", check_type_summary),
                    (
                        "Countries",
                        f"{len(countries)} tagged, {sites_without_country} sites "
                        f"({self._percent(sites_without_country, total_count)}%) "
                        "have no country tag",
                    ),
                ],
            ),
            (
                "Check strength",
                [
                    (
                        "Weak-signal checks",
                        f"{weak_checks}/{enabled_count} = {weak_perc}% "
                        "(status code checks, plus message checks missing a string)",
                    ),
                    (
                        "Status code checks",
                        f"{status_checks}/{enabled_count} = {status_checks_perc}% "
                        "(existence inferred from the HTTP code alone)",
                    ),
                    (
                        "Message checks missing a string",
                        f"{message_checks_one_factor}/{enabled_count} = {checks_perc}% "
                        "(presence or absence strings, not both)",
                    ),
                    (
                        "Message checks without presence markers",
                        f"{message_checks_no_presence}/{enabled_count} = {no_presence_perc}% "
                        "(subset of the line above, absence strings are the only signal)",
                    ),
                ],
            ),
            (
                "Special cases",
                [
                    ("Sites with probing", str(probing_count)),
                    ("Sites with activation", ", ".join(sorted(site_with_activation))),
                    (
                        "Sites behind bot protection",
                        f"{sum(protections.values())}"
                        + (f" ({protection_summary})" if protections else ""),
                    ),
                    (
                        "Sites with unreadable fields",
                        f"{sites_with_unknown_fields}"
                        + (f" ({unknown_summary})" if unknown_fields else ""),
                    ),
                ],
            ),
        ]

        output = []
        for title, rows in groups:
            if is_markdown:
                output.append(
                    f"### {title}\n\n"
                    + "\n".join(f"- **{label}:** {value}" for label, value in rows)
                )
            else:
                output.append(
                    f"{title}:\n"
                    + "\n".join(f"  {label}: {value}" for label, value in rows)
                )

        output += [
            self._format_top_items("countries", countries, 15, is_markdown),
            self._format_top_items("profile URLs", urls, 20, is_markdown),
            self._format_engine_stats(engine_total, engine_enabled, is_markdown),
            self._format_top_items("tags", tags, 20, is_markdown, self._tags),
        ]

        return "\n\n".join(output)

    def _format_engine_stats(self, engine_total, engine_enabled, is_markdown):
        """Format per-engine enabled/total counts, sorted by total descending."""
        output = "### Sites by engine\n\n" if is_markdown else "Sites by engine:\n"
        for engine, total in sorted(
            engine_total.items(), key=lambda x: x[1], reverse=True
        ):
            enabled = engine_enabled.get(engine, 0)
            perc = round(100 * enabled / total, 1) if total else 0.0
            if is_markdown:
                output += f"- `{engine}`: {enabled}/{total} ({perc}%)\n"
            else:
                output += f"{enabled}/{total} ({perc}%)\t{engine}\n"
        return output

    def _format_top_items(
        self, title, items_dict, limit, is_markdown, valid_items=None
    ):
        """Helper method to format top items lists"""
        output = f"### Top {limit} {title}\n\n" if is_markdown else f"Top {limit} {title}:\n"
        for item, count in sorted(items_dict.items(), key=lambda x: x[1], reverse=True)[
            :limit
        ]:
            if count == 1:
                break
            mark = (
                " (non-standard)"
                if valid_items is not None and item not in valid_items
                else ""
            )
            output += (
                f"- ({count})\t`{item}`{mark}\n"
                if is_markdown
                else f"{count}\t{item}{mark}\n"
            )
        return output
