import os
import os.path as path
import json
import sys
from typing import Any, Dict, List, Optional

SETTINGS_FILES_PATHS = [
    path.join(path.dirname(path.realpath(__file__)), "resources/settings.json"),
    # System-wide policy. Lets an administrator or a distribution package
    # configure Maigret without editing inside the installed package, whose
    # directory is read-only on a system-wide install anyway.
    '/etc/maigret/settings.json',
    path.expanduser('~/.maigret/settings.json'),
    path.join(os.getcwd(), 'settings.json'),
]
# May come with an untrusted folder, so it cannot choose where updates come from
# or where the OpenAI key is sent.
CWD_SETTINGS_PATH = SETTINGS_FILES_PATHS[-1]
CWD_IGNORED_SETTINGS = ('db_update_meta_url', 'openai_api_base_url')


# How a value is described to the user when it has the wrong type. Derived from
# the bundled settings file, so a new option is covered without editing a table.
_TYPE_REQUIREMENTS = {
    'boolean': 'true or false',
    'integer': 'an integer',
    'number': 'a number',
    'string': 'a string',
    'list': 'a list',
    'object': 'a JSON object',
}

# Options that must be whole integers (not floats, booleans, strings, or null).
# Keeping this explicit lets `timeout` stay a float-capable 'number'.
_INTEGER_OPTIONS = (
    'retries_count',
    'max_connections',
    'top_sites_count',
    'web_interface_port',
    'autoupdate_check_interval_hours',
)


def _value_type(value: Any) -> Optional[str]:
    """The JSON type of a value, or None for null (which any option may hold)."""
    # bool is a subclass of int, so it has to be tested first.
    if isinstance(value, bool):
        return 'boolean'
    if isinstance(value, (int, float)):
        return 'number'
    if isinstance(value, str):
        return 'string'
    if isinstance(value, list):
        return 'list'
    if isinstance(value, dict):
        return 'object'
    return None


def _reads_as(value: Any, expected: str) -> bool:
    """Whether a value can be read as `expected`, not only whether it already is.

    A settings file that works today keeps working: a number may be written in
    quotes ("60") and a boolean as 0 or 1, the two spellings the loader has
    always accepted in practice. Only a value that cannot be read at all — a
    number option set to "abc" — is reported.
    """
    value_type = _value_type(value)
    if expected == 'integer':
        return isinstance(value, int) and not isinstance(value, bool)
    if value_type == expected:
        return True
    if value is None and expected == 'string':
        # A string option may be set to null to unset it.
        return True
    if expected == 'number' and isinstance(value, str):
        text = value.strip()
        if not text:
            return False
        try:
            float(text)
        except ValueError:
            return False
        return True
    if expected == 'boolean' and isinstance(value, int) and not isinstance(value, bool):
        return value in (0, 1)
    return False


def _breaks_the_run(value: Any, expected: str) -> bool:
    """Whether a value makes Maigret fail where it did not fail before.

    A settings file that runs today has to keep running, so a value is only
    rejected when the option cannot be used at all: a number that is not a
    number, a path that is not a string, a mapping that is not an object.
    Everything else -- a boolean written as "true", a list option set to null --
    is passed through to the same code that handled it before this check
    existed, with a warning.
    """
    if expected == 'integer':
        # bool is a subclass of int, and null/float/str either crash with
        # TypeError in argparse/comparisons/slices or loop forever on retries.
        return not (isinstance(value, int) and not isinstance(value, bool))

    if value is None:
        # Every option may hold null: the code that reads it already does.
        return False

    if value is False and expected in ('string', 'object'):
        # `false` is how a file switches an option off, and every reader of a
        # string or object option tests it for truth before using it, so the
        # run is unaffected. A list option is different: iterating false
        # raises, which is why that one still stops.
        return False

    if expected == 'number':
        # bool is an int, and true/false have always worked as 1/0 here.
        if isinstance(value, (int, float)):
            return False
        if isinstance(value, str):
            try:
                float(value.strip())
            except ValueError:
                return True
            return False
        return True

    if expected == 'string':
        return not isinstance(value, str)

    if expected == 'boolean':
        # Anything is truthy or falsy, so a boolean option never breaks a run.
        return False

    if expected == 'list':
        return isinstance(value, (int, float, bool))

    if expected == 'object':
        return not isinstance(value, dict)

    return False


def _read_bundled_types() -> Dict[str, str]:
    """Option name -> JSON type, taken from the settings file Maigret ships.

    Reading the shipped file instead of keeping a second list keeps the check
    in step with new options. Read once at import, so the answer does not
    depend on anything a later caller patches.
    """
    try:
        with open(SETTINGS_FILES_PATHS[0], "r", encoding="utf-8") as file:
            bundled = json.load(file)
    except (OSError, ValueError):
        return {}

    if not isinstance(bundled, dict):
        return {}

    types: Dict[str, str] = {}
    for key, value in bundled.items():
        value_type = _value_type(value)
        if value_type:
            types[key] = (
                'integer'
                if value_type == 'number' and key in _INTEGER_OPTIONS
                else value_type
            )
        elif value is None and key in _NULL_DEFAULT_STRING_OPTIONS:
            # Shipped as null, but read as a string (or left null) everywhere.
            types[key] = "string"
    return types


# Options whose bundled value is null, so the file gives no type to compare
# with. Both hold a string or null; other types end the run in a traceback,
# except cookie_jar_file: false, which switches the cookie file off.
_NULL_DEFAULT_STRING_OPTIONS = ("proxy_url", "cookie_jar_file")

BUNDLED_OPTION_TYPES: Dict[str, str] = _read_bundled_types()


class Settings:
    # main maigret setting
    retries_count: int
    sites_db_path: str
    timeout: int
    max_connections: int
    recursive_search: bool
    info_extracting: bool
    cookie_jar_file: str
    ignore_ids_list: List
    reports_path: str
    proxy_url: str
    tor_proxy_url: str
    i2p_proxy_url: str
    domain_search: bool
    scan_all_sites: bool
    top_sites_count: int
    scan_disabled_sites: bool
    scan_sites_list: List
    self_check_enabled: bool
    print_not_found: bool
    print_check_errors: bool
    colored_print: bool
    show_progressbar: bool
    report_sorting: str
    json_report_type: str
    txt_report: bool
    csv_report: bool
    xmind_report: bool
    pdf_report: bool
    html_report: bool
    graph_report: bool
    neo4j_report: bool
    md_report: bool
    web_interface_port: int
    no_autoupdate: bool
    db_update_meta_url: str
    autoupdate_check_interval_hours: int
    cloudflare_bypass: dict

    # submit mode settings
    presence_strings: list
    supposed_usernames: list

    def __init__(self):
        pass

    def _describe(self, filename: str, key: str, value: Any, expected: str) -> str:
        return (
            f"Settings file '{filename}' sets '{key}' to "
            f"{json.dumps(value)}; {key} must be "
            f"{_TYPE_REQUIREMENTS[expected]}."
        )

    def _type_problem(self, filename: str, data: Dict[str, Any]) -> Optional[str]:
        """Describe the first value that breaks the run, or None when none does."""
        expected_types = BUNDLED_OPTION_TYPES

        for key, value in data.items():
            expected = expected_types.get(key)
            if expected is None:
                # Unknown option, or one whose bundled value is null: nothing
                # to compare against, so it is taken as given.
                continue

            if _breaks_the_run(value, expected):
                return self._describe(filename, key, value, expected)
            if key == "proxy_url" and value is False:
                # false switches a string option off elsewhere, but a proxy
                # switched off this way is printed as a proxy and crashes.
                return self._describe(filename, key, value, expected)

        return None

    def _type_warnings(self, filename: str, data: Dict[str, Any]) -> List[str]:
        """Values that are unusual but usable, reported without stopping the run.

        They are applied as they always were; only the message is new.
        """
        expected_types = BUNDLED_OPTION_TYPES
        warnings: List[str] = []

        for key, value in data.items():
            expected = expected_types.get(key)
            if expected is None or _reads_as(value, expected):
                continue
            if _breaks_the_run(value, expected):
                # Already reported as the error that ends the run.
                continue
            warnings.append(self._describe(filename, key, value, expected))

        return warnings

    def load(self, paths=None):
        was_inited = False

        if not paths:
            paths = SETTINGS_FILES_PATHS

        for filename in paths:
            data = {}

            # Reading and parsing are reported separately: a file that cannot
            # be opened (permissions) or decoded is not broken JSON, and
            # saying so sends the user looking in the wrong place.
            # UnicodeDecodeError is a ValueError, so it is caught first.
            try:
                with open(filename, "r", encoding="utf-8-sig") as file:
                    data = json.load(file)
            except FileNotFoundError:
                # treat as a normal situation
                continue
            except UnicodeDecodeError as error:
                return False, ValueError(
                    f"Settings file '{filename}' is not valid UTF-8: {str(error)}."
                )
            except OSError as error:
                return False, ValueError(
                    f"Could not read settings file '{filename}': {str(error)}."
                )
            except ValueError as error:
                return False, ValueError(
                    f"Problem with parsing json contents of "
                    f"settings file '{filename}':  {str(error)}."
                )

            if not isinstance(data, dict):
                return False, ValueError(
                    f"Problem with parsing json contents of "
                    f"settings file '{filename}':  Settings must be a JSON object."
                )

            if (
                filename == CWD_SETTINGS_PATH
                # run from a trusted file's own folder, it is that trusted file
                and filename not in SETTINGS_FILES_PATHS[:-1]
            ):
                for key in CWD_IGNORED_SETTINGS:
                    if data.pop(key, None) is not None:
                        print(
                            f"Warning: ignoring {key} from '{filename}'; "
                            "set it in ~/.maigret/settings.json instead.",
                            file=sys.stderr,
                        )

            problem = self._type_problem(filename, data)
            if problem:
                return False, ValueError(problem)

            for warning in self._type_warnings(filename, data):
                # Printed rather than logged: the settings are read before the
                # log level is set, and a value that changes a run has to be
                # visible without --verbose.
                print(f"Warning: {warning}", file=sys.stderr)

            self.__dict__.update(data)
            if data:
                was_inited = True

        return (
            was_inited,
            f'None of the default settings files found: {", ".join(paths)}',
        )

    @property
    def json(self):
        return self.__dict__
