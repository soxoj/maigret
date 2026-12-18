# coding: utf8
import ast
import difflib
import hashlib
import re
import random
import string
import sys
from typing import Any, List, Optional, Tuple

from markupsafe import Markup, escape


def read_input_file(
    path: str, supported_ids: Tuple[str, ...]
) -> List[Tuple[str, Optional[str]]]:
    """Read identifiers from a file, one per line; '-' means stdin.

    A line is either a bare value, or ``id_type:value`` where the prefix is one
    of the supported id types. Blank lines and lines starting with # are
    skipped. Bare values get their type from --id-type, resolved by the caller,
    and duplicates are left alone: they collapse in the caller's dict anyway.
    """
    if path == '-':
        text = sys.stdin.read()
    else:
        with open(path, encoding='utf-8') as f:
            text = f.read()

    text = text.removeprefix("\ufeff")

    entries: List[Tuple[str, Optional[str]]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue

        prefix, separator, value = line.partition(':')
        value = value.strip()
        if separator and value and prefix in supported_ids:
            entries.append((value, prefix))
            continue

        # A prefix that almost spells an id type is a typo, not a value. Values
        # with a colon in them (URLs and the like) are far enough from every
        # supported type that they stay silent.
        if (
            separator
            and prefix not in supported_ids
            and difflib.get_close_matches(prefix, supported_ids, n=1, cutoff=0.8)
        ):
            print(
                f"Unknown id type '{prefix}', taking the whole line as a value: {line}",
                file=sys.stderr,
            )

        entries.append((line, None))

    return entries


_FILENAME_UNSAFE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
_FILENAME_PART_MAX_BYTES = 100


def report_filename_part(username: str) -> str:
    """Make a username safe to put inside a report file name.

    Path separators and the characters Windows forbids in file names become
    ``_``. A name that would still be too long for a file system (a username
    pulled from a profile page can be anything) is cut and given a short hash so
    that two long names that start alike keep different files.
    """
    safe = _FILENAME_UNSAFE.sub("_", username)
    encoded = safe.encode("utf-8")
    if len(encoded) <= _FILENAME_PART_MAX_BYTES:
        return safe
    digest = hashlib.sha1(encoded).hexdigest()[:8]
    head = encoded[: _FILENAME_PART_MAX_BYTES - 9].decode("utf-8", errors="ignore")
    return f"{head}_{digest}"


DEFAULT_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36",
]


class CaseConverter:
    @staticmethod
    def camel_to_snake(camelcased_string: str) -> str:
        return re.sub(r"(?<!^)(?=[A-Z])", "_", camelcased_string).lower()

    @staticmethod
    def snake_to_camel(snakecased_string: str) -> str:
        formatted = "".join(word.title() for word in snakecased_string.split("_"))
        if not formatted:
            return formatted
        result = formatted[0].lower() + formatted[1:]
        return result

    @staticmethod
    def snake_to_title(snakecased_string: str) -> str:
        words = snakecased_string.split("_")
        words[0] = words[0].title()
        return " ".join(words)


def is_country_tag(tag: str) -> bool:
    """detect if tag represent a country"""
    return bool(re.match("^([a-zA-Z]){2}$", tag)) or tag == "global"


_LINK_RE = re.compile(r"^(?:https?://|www\.)\S", re.IGNORECASE)


def enrich_link_str(link) -> str:
    # Extracted profile values are not always strings (counters, flags,
    # nested objects, None). Rendering one used to raise AttributeError on
    # .strip() and abort the whole HTML/PDF report.
    if link is None:
        return ""
    if not isinstance(link, str):
        link = str(link)
    link = link.strip()
    if _LINK_RE.match(link):
        # A bare "www." link has no scheme, so as an href it would resolve
        # relative to the report file instead of opening the site.
        href = link if "//" in link.split("?", 1)[0] else "http://" + link
        # escape the link to avoid XSS; Markup keeps the <a> tag itself intact
        # under the template's autoescaping.
        return Markup(
            f'<a class="auto-link" href="{escape(href)}">{escape(link)}</a>'
        )
    return link


class URLMatcher:
    _HTTP_URL_RE_STR = r"^https?://(www\.|m\.)?(.+)$"
    HTTP_URL_RE = re.compile(_HTTP_URL_RE_STR, re.IGNORECASE)
    USERNAME_GROUP = "_maigret_username"

    @classmethod
    def extract_main_part(self, url: str) -> str:
        match = self.HTTP_URL_RE.search(url)
        if match and match.group(2):
            return match.group(2).rstrip("/")

        return ""

    @classmethod
    def make_profile_url_regexp(self, url: str, username_regexp: str = ""):
        url_main_part = self.extract_main_part(url)
        prepared_username_regexp = (username_regexp or ".+?").lstrip('^').rstrip('$')
        if username_regexp.startswith('^') and not username_regexp.endswith('$'):
            # Maigret applies regexCheck with re.search, so "^[^0-9]" means "does
            # not start with a digit", and the rest of the username is free.
            prepared_username_regexp += r"[^/?#]*"

        url_regexp = f"({prepared_username_regexp})".join(
            re.escape(part) for part in url_main_part.split("{username}")
        )
        url_regexp = url_regexp.replace(
            f"({prepared_username_regexp})",
            f"(?P<{self.USERNAME_GROUP}>{prepared_username_regexp})",
            1,
        )
        # A profile link often carries a trailing slash, a query string or a
        # fragment (``/alice/``, ``/alice?tab=repos``); allow them after the
        # username so they neither break a username regexp nor end up in it.
        regexp_str = self._HTTP_URL_RE_STR.replace(
            "(.+)$", url_regexp + r"/?(?:[?#].*)?$"
        )

        return re.compile(regexp_str, re.IGNORECASE)


def ascii_data_display(data: str) -> Any:
    try:
        return ast.literal_eval(data)
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        return data


def get_dict_ascii_tree(items, prepend="", new_line=True):
    new_result = b'\xe2\x94\x9c'.decode()
    h_line = b'\xe2\x94\x80'.decode()
    last_result = b'\xe2\x94\x94'.decode()
    skip_result = b'\xe2\x94\x82'.decode()

    text = ""
    for num, item in enumerate(items):
        box_symbol = (
            new_result + h_line if num != len(items) - 1 else last_result + h_line
        )

        if isinstance(item, tuple):
            field_name, field_value = item
            if isinstance(field_value, str) and field_value.startswith("['"):
                is_last_item = num == len(items) - 1
                prepend_symbols = " " * 3 if is_last_item else f" {skip_result} "
                data = ascii_data_display(field_value)
                # Text that only looks like a list ("['a', ") stays as it is,
                # otherwise the tree would print it one character per line.
                if isinstance(data, (list, tuple, set)):
                    field_value = get_dict_ascii_tree(data, prepend_symbols)
            text += f"\n{prepend}{box_symbol}{field_name}: {field_value}"
        else:
            text += f"\n{prepend}{box_symbol} {item}"

    if not new_line:
        text = text[1:]

    return text


def get_random_user_agent():
    return random.choice(DEFAULT_USER_AGENTS)


def get_match_ratio(base_strs: list):
    def get_match_inner(s: str):
        return round(
            max(
                [
                    difflib.SequenceMatcher(a=s.lower(), b=s2.lower()).ratio()
                    for s2 in base_strs
                ],
                default=0.0,
            ),
            2,
        )

    return get_match_inner


def generate_random_username():
    return ''.join(random.choices(string.ascii_lowercase, k=10))


def is_plausible_username(value: Any) -> bool:
    """Reject obviously non-username strings extracted from sites' identity data.

    Extractor schemes occasionally populate fields named like ``*_username``
    with URLs (e.g. ``instagram_username`` -> ``https://instagram.com/X``) or
    emails (e.g. ``your_username`` -> ``user@example.com``). Feeding such a
    value back into a site URL template produces broken requests on every
    subsequent site, which manifests as a cascade of false errors and the
    "wrong username" symptom in #1403.
    """
    if not isinstance(value, str):
        return False
    s = value.strip()
    if not s:
        return False
    if "://" in s or s.startswith(("http://", "https://", "www.", "//")):
        return False
    if "/" in s:
        return False
    if any(c.isspace() for c in s):
        return False
    if "@" in s and "." in s:
        return False
    return True


def parse_username_list(value: Any, logger, key: str = "") -> List[str]:
    """Return the plausible usernames held by a ``*_usernames`` extractor field.

    The field is normally a serialized list ("['a', 'b']"), but a real list
    is accepted too. Anything else is logged and ignored.
    """
    if isinstance(value, str):
        try:
            value = ast.literal_eval(value)
        except Exception as e:
            logger.warning(e)
            return []

    if not isinstance(value, (list, tuple, set)):
        logger.debug(f"Ignored non-list value under key {key!r}: {value!r}")
        return []

    results = []
    for item in value:
        if is_plausible_username(item):
            results.append(item)
        else:
            logger.debug(
                f"Rejected non-username item from list under key {key!r}: {item!r}"
            )
    return results


def extract_usernames(info, logger):
    """Extract plausible usernames from socid_extractor results.

    Supports single username fields (e.g. ``profile_username``) and
    serialized username lists (e.g. ``other_usernames``). Invalid values
    such as URLs or emails are rejected via ``is_plausible_username``.
    """
    results = []

    for key, value in info.items():
        if "username" in key and "usernames" not in key:
            if is_plausible_username(value):
                results.append(value)
            else:
                logger.debug(
                    f"Rejected non-username value extracted "
                    f"under key {key!r}: {value!r}"
                )
        elif "usernames" in key:
            results.extend(parse_username_list(value, logger, key))

    return results


def close_name_matches(
    name: str, known: List[str], n: int = 3, cutoff: float = 0.6
) -> List[str]:
    """Return up to ``n`` close matches, keeping the original spelling of each."""
    lower_to_canonical: dict[str, str] = {}
    for item in known:
        lower_to_canonical.setdefault(item.lower(), item)
    matches = difflib.get_close_matches(
        name.lower(), list(lower_to_canonical.keys()), n=n, cutoff=cutoff
    )
    return [lower_to_canonical[match] for match in matches]
