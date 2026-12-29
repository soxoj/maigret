"""Console and query notification helpers.

This module defines objects for notifying the caller about the results of queries.
"""

import errno
import importlib.metadata
import json
import os
import re
import sys
import unicodedata
from urllib.request import url2pathname

from colorama import Fore, Style, init

from .__version__ import __version__
from .result import MaigretCheckStatus, KeywordMatchStatus
from .utils import ascii_data_display, get_dict_ascii_tree


# Set once stdout's reader has gone away (`maigret USER | head`). Every later
# write raises BrokenPipeError, and the traceback that follows is the only
# thing the user gets to see, so output is dropped from then on.
_STDOUT_GONE = False

def _silence_stdout() -> None:
    """Stop writing to a stdout whose reader has gone.

    Pointing fd 1 at /dev/null also keeps the interpreter's own shutdown flush
    from writing to the closed pipe, which otherwise prints an "Exception
    ignored in: <_io.TextIOWrapper name='<stdout>'>" line after the output has
    already stopped.
    """
    global _STDOUT_GONE
    _STDOUT_GONE = True
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
    except OSError:
        return
    try:
        os.dup2(devnull, sys.stdout.fileno())
    except (AttributeError, OSError, ValueError):
        # A captured or replaced stdout has no real fd; the flag is enough.
        pass
    finally:
        os.close(devnull)

def _handle_write_error(error: OSError) -> None:
    """A reader that went away is expected; any other write failure is not.

    A full disk (ENOSPC) or an I/O error means the output the user asked for
    was not written, and it has to surface instead of being read as a closed
    pipe and dropped.
    """
    if error.errno in (errno.EPIPE, errno.EBADF):
        _silence_stdout()
        return
    raise error


def _write_stdout(text: str) -> None:
    """sys.stdout.write() that survives the reader closing the pipe."""
    if _STDOUT_GONE:
        return
    try:
        sys.stdout.write(text)
    except OSError as e:
        _handle_write_error(e)
    except ValueError:
        _silence_stdout()
# --- what may go on the terminal -------------------------------------------

# Whitespace inside a value is collapsed to a space: the notifier prints one
# account per line and the extracted-data tree under it assumes single-line
# values.
_LINE_BREAKING_CONTROLS = "\t\n\r\v\f"

# A whole escape sequence, not just its ESC: dropping the ESC alone printed a
# site name of "Ev\x1b[31mil" as "Ev[31mil". CSI (colour, cursor, erase), OSC
# (window title, hyperlinks) and the two-character escapes are the forms a page
# can use here.
_ANSI_SEQUENCE = re.compile(
    r"\x1b\[[0-?]*[ -/]*[@-~]"  # CSI ... final byte
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?"  # OSC ... BEL or string terminator
    r"|\x1b[@-_]"  # other two-character escapes
)

# Kept even though they are format characters: U+200C (ZWNJ) is what joins the
# letters of a Persian or Urdu word, and U+200D (ZWJ) is what makes a family
# emoji one glyph. Neither reorders a line, which is what the rest of Cf is
# dropped for.
_KEPT_FORMAT_CHARS = "\u200c\u200d"


def _printable_text(text) -> str:
    """Return text as it is safe to put on a terminal line.

    Everything printed here that came from somewhere else (the extracted
    fields of a profile page, the error text, the site name, the username) is
    data the terminal will obey. A page whose "full name" is
    "\\x1b[2J\\x1b]0;pwned\\x07" cleared the screen it was reported on, and a
    name carrying U+202E reversed the rest of the line. C0/C1 controls and the
    format characters that reorder or hide text are dropped; printable text,
    including non-Latin scripts, is left exactly as it is.
    """
    text = str(text)
    if text.isprintable():
        return text
    text = _ANSI_SEQUENCE.sub("", text)
    kept = []
    for char in text:
        if char in _LINE_BREAKING_CONTROLS:
            kept.append(" ")
        elif char in _KEPT_FORMAT_CHARS:
            kept.append(char)
        elif unicodedata.category(char) in ("Cc", "Cf"):
            continue
        else:
            kept.append(char)
    return "".join(kept)


def _printable_value(value):
    """_printable_text() for one extracted-data field, whose value is a
    string, or a list of them when the page listed links or accounts."""
    if isinstance(value, str):
        value = _printable_text(value)
        # The tree parses a list given as text, and that turns an escaped
        # control character ("\\x1b") back into the real one.
        if value.startswith(("['", '["')):
            data = ascii_data_display(value)
            if isinstance(data, list):
                return str(_printable_value(data))
        return value
    if isinstance(value, (list, tuple)):
        return [_printable_value(item) for item in value]
    return value


def printable_fields(items):
    """Extracted (name, value) pairs as they are safe to print in the tree.

    Both halves of a field are page-controlled, and the tree is printed as one
    account's block of lines: a value carrying a newline or a terminal escape
    would break out of it.
    """
    return [(_printable_text(k), _printable_value(v)) for k, v in items]


def _illegal_reason(result) -> str:
    """Why a site was not checked.

    An ILLEGAL result used to print "Illegal Username Format For This Site!"
    for every reason: a disabled entry, an entry that takes another identifier
    type, a site with no gateway configured, and a name the entry's regex
    rejects. A run by email or phone lands most entries here, so the terminal
    blamed the username for thousands of sites that were simply skipped.
    """
    err = getattr(result, "error", None)
    err_type = getattr(err, "type", "") if err else ""
    err_desc = getattr(err, "desc", "") if err else ""

    if err_type == "Check is disabled":
        return "Search is disabled for this site"
    if err_type == "Unsupported identifier type":
        return "Not checked: this site takes another identifier type"
    if err_type == "Skipped":
        return "Not checked: " + (
            err_desc or "this site needs a gateway that is not configured"
        )
    if err_type and err_type != "Unsupported username format":
        return "Not checked: " + str(err)
    return "Illegal Username Format For This Site!"


class QueryNotifyPrint:
    """Query Notify Print Object.

    Query notify class that prints results.
    """

    def __init__(
        self,
        result=None,
        verbose=False,
        print_found_only=False,
        skip_check_errors=False,
        color=True,
        silent=False,
        show_confidence=False,
    ):
        """Create Query Notify Print Object.

        Contains information about a specific method of notifying the results
        of a query.

        Keyword Arguments:
        self                   -- This object.
        result                 -- Object of type QueryResult() containing
                                  results for this query.
        verbose                -- Boolean indicating whether to give verbose output.
        print_found_only       -- Boolean indicating whether to only print found sites.
        color                  -- Boolean indicating whether to color terminal output

        Return Value:
        Nothing.
        """

        # Colorama module's initialization.
        init(autoreset=True)

        self.result = result
        self.verbose = verbose
        self.print_found_only = print_found_only
        self.skip_check_errors = skip_check_errors
        self.color = color
        self.silent = silent
        self.show_confidence = show_confidence

        return

    def make_colored_terminal_notify(
        self, status, text, status_color, text_color, appendix
    ):
        text = [
            f"{Style.BRIGHT}{Fore.WHITE}[{status_color}{status}{Fore.WHITE}]"
            + f"{text_color} {text}: {Style.RESET_ALL}"
            + f"{appendix}"
        ]
        return "".join(text)

    def make_simple_terminal_notify(
        self, status, text, status_color, text_color, appendix
    ):
        return f"[{status}] {text}: {appendix}"

    def make_terminal_notify(self, *args):
        if self.color:
            return self.make_colored_terminal_notify(*args)
        else:
            return self.make_simple_terminal_notify(*args)

    def start(self, message=None, id_type="username"):
        """Notify Start.

        Will print the title to the standard output.

        Keyword Arguments:
        self                   -- This object.
        message                -- String containing username that the series
                                  of queries are about.

        Return Value:
        Nothing.
        """

        if self.silent:
            return

        title = f"Checking {id_type}"
        if message is not None:
            message = _printable_text(message)
        if self.color:
            _print_encodable(
                Style.BRIGHT
                + Fore.GREEN
                + "["
                + Fore.YELLOW
                + "*"
                + Fore.GREEN
                + f"] {title}"
                + Fore.WHITE
                + f" {message}"
                + Fore.GREEN
                + " on:"
            )
        else:
            _print_encodable(f"[*] {title} {message} on:")

    def finish(self, message=None):
        # Hook called at the end of a run. Currently a no-op; kept on the
        # surface because the search loop calls it (checking.py:finish()).
        return

    def _colored_print(self, fore_color, msg):
        if self.color:
            _print_encodable(Style.BRIGHT + fore_color + msg)
        else:
            _print_encodable(msg)

    def success(self, message, symbol="+"):
        msg = f"[{symbol}] {_printable_text(message)}"
        self._colored_print(Fore.GREEN, msg)

    def warning(self, message, symbol="-", advice=None):
        """Print a warning. When ``advice`` is supplied it is appended after
        the headline in *normal* weight (same colour), so the actionable
        text reads as guidance rather than as part of the alarm itself."""
        msg = f"[{symbol}] {_printable_text(message)}"
        if advice:
            advice = _printable_text(advice)
        if advice and self.color:
            # Bold + yellow for the count line; turn off bold for the advice
            # but keep the yellow until the line is reset at the end.
            _print_encodable(
                Style.BRIGHT + Fore.YELLOW + msg
                + Style.NORMAL + ". " + advice
                + Style.RESET_ALL
            )
        elif advice:
            # No-colour mode: dot separator is enough to distinguish the
            # parts, no ANSI codes leak into the output.
            _print_encodable(f"{msg}. {advice}")
        else:
            self._colored_print(Fore.YELLOW, msg)

    def info(self, message, symbol="*"):
        msg = f"[{symbol}] {_printable_text(message)}"
        self._colored_print(Fore.BLUE, msg)

    def enrich(self, message, symbol="*", verbose_only=False):
        """Magenta line for --enrich events. verbose_only=True hides the line
        unless the notifier was constructed with verbose=True."""
        if verbose_only and not self.verbose:
            return
        _write_stdout("\x1b[1K\r")
        msg = f"[{symbol}] {_printable_text(message)}"
        self._colored_print(Fore.MAGENTA, msg)

    def update(self, result, is_similar=False):
        """Notify Update.

        Will print the query result to the standard output.

        Keyword Arguments:
        self                   -- This object.
        result                 -- Object of type QueryResult() containing
                                  results for this query.

        Return Value:
        Nothing.
        """
        if self.silent:
            return

        notify = None
        self.result = result

        ids_data_text = ""
        if self.result.ids_data:
            items = self.result.ids_data.items()
            if not self.verbose:
                # _extractor is metadata from socid_extractor 0.1+; hide in default view
                items = [(k, v) for k, v in items if k != "_extractor"]
            ids_data_text = get_dict_ascii_tree(printable_fields(items), " ")

        # Output to the terminal is desired.
        if result.status == MaigretCheckStatus.CLAIMED:
            site_text = _printable_text(result.site_name)
            site_url_user = _printable_text(result.site_url_user)
            if self.show_confidence and result.confidence:
                # padded to the longest tag, "[conf medium]", so site names line up
                site_text = f"{f'[conf {result.confidence}]':<13} {site_text}"
            # Check if this is a keyword match
            if (result.keyword_match_status == KeywordMatchStatus.KEYWORD_FOUND and 
                result.keywords):
                # Keyword-context match: site contains username + at least one keyword
                color = Fore.LIGHTGREEN_EX
                status = "++"
                notify = self.make_terminal_notify(
                    status,
                    site_text,
                    color,
                    color,
                    site_url_user + ids_data_text,
                )
            else:
                # Normal claimed site
                color = Fore.BLUE if is_similar else Fore.GREEN
                status = "?" if is_similar else "+"
                notify = self.make_terminal_notify(
                    status,
                    site_text,
                    color,
                    color,
                    site_url_user + ids_data_text,
                )
        elif result.status == MaigretCheckStatus.AVAILABLE:
            if not self.print_found_only:
                notify = self.make_terminal_notify(
                    "-",
                    _printable_text(result.site_name),
                    Fore.RED,
                    Fore.YELLOW,
                    "Not found!" + ids_data_text,
                )
        elif result.status == MaigretCheckStatus.UNKNOWN:
            if not self.skip_check_errors:
                notify = self.make_terminal_notify(
                    "?",
                    _printable_text(result.site_name),
                    Fore.RED,
                    Fore.RED,
                    _printable_text(self.result.error) + ids_data_text,
                )
        elif result.status == MaigretCheckStatus.ILLEGAL:
            if not self.print_found_only:
                text = _illegal_reason(result)
                notify = self.make_terminal_notify(
                    "-",
                    _printable_text(result.site_name),
                    Fore.RED,
                    Fore.YELLOW,
                    text + ids_data_text,
                )
        else:
            # It should be impossible to ever get here...
            raise ValueError(
                f"Unknown Query Status '{str(result.status)}' for "
                f"site '{self.result.site_name}'"
            )

        if notify:
            _write_stdout("\x1b[1K\r")
            _print_encodable(notify)

        return notify

    def __str__(self):
        """Convert Object To String.

        Keyword Arguments:
        self                   -- This object.

        Return Value:
        Nicely formatted string to get information about this object.
        """
        result = str(self.result)

        return result


PATREON_URL = "https://www.patreon.com/soxoj"
AGENTS_DOCS_URL = "https://maigret.readthedocs.io/en/latest/ai-agents.html"


def _git_head(repo_path: str) -> str:
    """Read the checked-out commit without running git. Handles a worktree,
    where .git is a file pointing at the real gitdir, and a packed ref."""
    gitdir = os.path.join(repo_path, ".git")
    if os.path.isfile(gitdir):
        with open(gitdir, encoding="utf-8") as f:
            gitdir = f.read().split("gitdir:", 1)[-1].strip()
    try:
        with open(os.path.join(gitdir, "HEAD"), encoding="utf-8") as f:
            head = f.read().strip()
    except OSError:
        return ""
    if not head.startswith("ref:"):
        return head
    ref = head.split(" ", 1)[1]
    # A worktree keeps only HEAD; branch refs live in the main repository,
    # which its commondir file points at.
    try:
        with open(os.path.join(gitdir, "commondir"), encoding="utf-8") as f:
            gitdir = os.path.join(gitdir, f.read().strip())
    except OSError:
        pass
    try:
        with open(os.path.join(gitdir, ref), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        pass
    packed = os.path.join(gitdir, "packed-refs")
    try:
        with open(packed, encoding="utf-8") as f:
            for line in f:
                if line.rstrip().endswith(" " + ref):
                    return line.split(" ", 1)[0]
    except OSError:
        pass
    return ""


def _version_label() -> str:
    """Version for the banner, with the commit appended when this is not an
    installed release. The version string alone cannot tell 0.6.6 from main,
    which is 0.6.6 plus a few hundred commits, so a bug report from a git
    checkout would otherwise name a release that never had the bug.
    """
    try:
        raw = importlib.metadata.Distribution.from_name("maigret").read_text(
            "direct_url.json"
        )
        if not raw:
            return __version__
        info = json.loads(raw)
        commit = (info.get("vcs_info") or {}).get("commit_id", "")
        if not commit and (info.get("dir_info") or {}).get("editable"):
            url = info.get("url", "")
            if url.startswith("file://"):
                commit = _git_head(url2pathname(url[len("file://") :]))
        if commit:
            return f"{__version__}+{commit[:7]}"
    except Exception:
        pass
    return __version__


INTRO_TEXT = f"MAIGRET {_version_label()} - collect a dossier by username from thousands of sites"


def _print_encodable(text: str) -> None:
    """Print text the active stdout encoding may not be able to represent.

    On Windows, Python takes stdout's encoding from the process ANSI
    codepage, which is cp1252 on a default install and has no U+2665. The
    banners below carry one, so printing them raised UnicodeEncodeError
    before a single site was checked, and --no-color did not help because
    the character sits in that branch too. PYTHONIOENCODING cannot rescue
    the PyInstaller build, which ignores PYTHON* environment variables.

    Every line this module writes goes through here for the same reason.
    A run reaches text the codepage cannot hold in two ordinary ways: the
    --enrich notifications built in checking.py carry U+2192, and extracted
    profile fields carry whatever script the page was written in. Both
    arrive mid-scan, so the crash discarded work already done.

    Catching the write rather than reconfiguring the stream is deliberate:
    colorama's init() replaces sys.stdout with a wrapper that has no
    reconfigure(), so a stream-level fix would depend on running first.

    A closed pipe is the other way this write fails. `maigret USER | head`
    ends the reader after its last line, and the next print raised
    BrokenPipeError, so the run finished as a traceback in the middle of the
    user's terminal. Output is dropped from that point instead.
    """
    if _STDOUT_GONE:
        return
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "ascii"
        try:
            print(text.encode(encoding, errors="replace").decode(encoding, errors="replace"))
        except OSError as e:
            _handle_write_error(e)
        except ValueError:
            _silence_stdout()
    except OSError as e:
        _handle_write_error(e)
    except ValueError:
        _silence_stdout()

def _format_intro(use_color: bool) -> str:
    if not use_color:
        return f"[+] {INTRO_TEXT}"
    tag = f"{Style.BRIGHT}{Fore.WHITE}[{Fore.GREEN}+{Fore.WHITE}]{Style.RESET_ALL}"
    text = f"{Style.BRIGHT}{Fore.GREEN}{INTRO_TEXT}{Style.RESET_ALL}"
    return f"{tag} {text}"


def print_intro_banner(no_color: bool = False, silent: bool = False) -> None:
    """Print the Maigret intro tagline. Skipped only in silent (--ai) mode."""
    if silent:
        return
    _print_encodable(_format_intro(use_color=not no_color))


def _format_donate_banner(use_color: bool) -> str:
    title = "Support Maigret — sites database & development"
    link_label = "Donate on Patreon:"

    if not use_color:
        return f"[♥] {title}\n[♥] {link_label} {PATREON_URL}"

    tag = f"{Style.BRIGHT}{Fore.WHITE}[{Fore.RED}♥{Fore.WHITE}]{Style.RESET_ALL}"
    title_c = f"{Style.BRIGHT}{Fore.WHITE}{title}{Style.RESET_ALL}"
    label_c = f"{Style.BRIGHT}{Fore.WHITE}{link_label}{Style.RESET_ALL}"
    url_c = f"{Style.BRIGHT}{Fore.RED}{PATREON_URL}{Style.RESET_ALL}"
    return f"{tag} {title_c}\n{tag} {label_c} {url_c}"


def print_donate_banner(no_color: bool = False, silent: bool = False) -> None:
    """Print a colored donation banner. Skipped only in silent (--ai) mode."""
    if silent or _STDOUT_GONE:
        return
    try:
        is_terminal = sys.stdout.isatty()
    except (OSError, ValueError):
        is_terminal = False
    if not is_terminal:
        # piped output is read by a script or an AI agent, not by a donor
        _print_encodable(f"[i] Running from a script or an AI agent? {AGENTS_DOCS_URL}")
        return
    _print_encodable(_format_donate_banner(use_color=not no_color))

