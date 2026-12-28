"""What the console notifier is allowed to put on the terminal.

The values it prints are not all ours. The extracted fields of a profile page,
the error text, the site name and the username all arrive from outside, and a
terminal obeys what it is given: a page whose "full name" carries ESC[2J clears
the screen the report is printed on, and a value carrying U+202E reverses the
rest of the line. What is printed has to be the page's text and nothing else.
"""

import builtins
import json
import sys
from importlib import import_module
from unittest.mock import Mock

import pytest

from maigret import notify as notify_module
from maigret.errors import CheckError
from maigret.notify import QueryNotifyPrint
from maigret.result import MaigretCheckResult, MaigretCheckStatus

# "from maigret import maigret" gives the function of the same name
maigret_module = import_module("maigret.maigret")

ESC = "\x1b"


def claimed(ids_data=None, site_name="TEST_SITE", url="http://example.com/test"):
    result = MaigretCheckResult(
        username="test",
        status=MaigretCheckStatus.CLAIMED,
        site_name=site_name,
        site_url_user=url,
    )
    result.ids_data = ids_data
    return result


def unknown(error_text, site_name="TEST_SITE"):
    result = MaigretCheckResult(
        username="test",
        status=MaigretCheckStatus.UNKNOWN,
        site_name=site_name,
        site_url_user="http://example.com/test",
    )
    result.error = CheckError("Type", error_text)
    return result


def available(site_name="TEST_SITE"):
    return MaigretCheckResult(
        username="test",
        status=MaigretCheckStatus.AVAILABLE,
        site_name=site_name,
        site_url_user="http://example.com/test",
    )


def _capture_print(monkeypatch):
    captured = []
    monkeypatch.setattr(
        builtins, "print", lambda *a, **kw: captured.append(a[0] if a else "")
    )
    return captured


# --- page-controlled values -------------------------------------------------


def test_extracted_field_escape_sequences_are_dropped():
    """A profile page decides the value of every extracted field. Printing it
    verbatim let the page move the cursor, clear the screen or set the window
    title of the terminal the report was read in."""
    result = claimed({"fullname": "Bob" + ESC + "[2J" + ESC + "]0;pwned\x07"})
    out = QueryNotifyPrint(color=False).update(result)

    assert ESC not in out
    assert "\x07" not in out
    # The visible text is kept; the sequence, including the window title it
    # tried to set, is gone.
    assert "Bob" in out
    assert "pwned" not in out


def test_newline_inside_a_field_value_stays_on_one_line():
    """The data block is one indented line per field. A multi-line value broke
    out of it and looked like further result lines."""
    result = claimed({"bio": "first line\nsecond line"})
    out = QueryNotifyPrint(color=False).update(result)

    assert "first line second line" in out
    assert out.count("\n") == 1


def test_bidi_override_in_a_field_value_is_dropped():
    """U+202E reverses everything printed after it, which can make a link read
    as a different host than the one it points at."""
    result = claimed({"fullname": "abc\u202edef"})
    out = QueryNotifyPrint(color=False).update(result)

    assert "\u202e" not in out
    assert "abcdef" in out


def test_non_latin_field_values_are_kept():
    """Dropping what a terminal obeys must not drop the scripts the tool
    exists to report on."""
    result = claimed({"fullname": "Пользователь 😀"})
    out = QueryNotifyPrint(color=False).update(result)

    assert "Пользователь 😀" in out


def test_zero_width_joiners_are_kept():
    """U+200C is what joins the letters of a Persian word and U+200D is what
    makes a family emoji one glyph. Both are format characters, and both print
    as they are on main, so dropping them changes names that were fine."""
    persian = "\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645"
    family = "\U0001F468\u200d\U0001F469\u200d\U0001F467"

    assert notify_module._printable_text(persian) == persian
    assert notify_module._printable_text(family) == family


def test_bidi_control_inside_a_word_is_still_dropped():
    assert notify_module._printable_text("abc\u202edef") == "abcdef"


def test_list_valued_field_is_sanitised_too():
    """A list value is rendered with repr(), which already escapes control
    characters; the sanitiser must not mangle the links themselves."""
    result = claimed({"ids_links": ["http://a.example" + ESC + "[0m", "http://b.example"]})
    out = QueryNotifyPrint(color=False).update(result)

    assert ESC not in out
    assert "http://a.example" in out and "http://b.example" in out


def test_list_given_as_text_is_sanitised_after_it_is_parsed():
    """socid_extractor returns lists as their repr(). The escapes in it are plain
    text until the tree parses the list to print one item per line."""
    links = ["http://a.example" + ESC + "[2J", "first\nsecond", "it's"]
    out = QueryNotifyPrint(color=False).update(claimed({"links": str(links)}))

    assert ESC not in out
    assert "├─ http://a.example\n" in out
    assert "├─ first second\n" in out
    assert "└─ it's" in out


def test_double_quoted_list_given_as_text_is_sanitised():
    """Not every list text starts with ['. socid_extractor builds some with
    json.dumps(), and repr() switches to double quotes when the first item
    has an apostrophe in it."""
    for text, first in [
        (json.dumps(["http://a.example" + ESC + "[2J", "b"]), "http://a.example"),
        (str(["O'Brien" + ESC + "[2J", "b"]), "O'Brien"),
    ]:
        assert text.startswith('["')
        out = QueryNotifyPrint(color=False).update(claimed({"links": text}))

        assert ESC not in out
        assert "├─ " + first + "\n" in out
        assert "└─ b" in out


def test_list_text_is_sanitised_before_it_is_parsed():
    """An escape in front of the first quote hides the list from the parser
    until it is dropped."""
    text = "[" + ESC + "[31m" + repr("http://a.example" + ESC + "[2J") + "]"
    out = QueryNotifyPrint(color=False).update(claimed({"links": text}))

    assert ESC not in out
    assert "└─ http://a.example" in out


def test_parse_output_is_sanitised(monkeypatch, capsys):
    """--parse prints the same page-controlled fields outside the notifier."""
    fields = {"fullname": "Bob" + ESC + "[2J", "links": str(["a" + ESC + "[2J"])}
    monkeypatch.setattr(maigret_module, "_fetch_page", lambda *args: "page")
    monkeypatch.setattr(maigret_module, "extract", lambda page: fields)
    maigret_module.extract_ids_from_page("http://example.com/bob", Mock())

    out = capsys.readouterr().out
    assert ESC not in out
    assert "fullname: Bob\n" in out
    assert "─ a " in out


def test_field_names_are_sanitised():
    result = claimed({"name" + ESC + "[31m": "value"})
    out = QueryNotifyPrint(color=False).update(result)

    assert ESC not in out
    assert "name: value" in out


def test_site_name_escapes_are_dropped():
    """The site database is data too: a broken entry should not repaint the
    terminal of everyone who checks that site."""
    out = QueryNotifyPrint(color=False).update(claimed(site_name="Ev" + ESC + "[31mil"))
    assert ESC not in out and "Evil" in out

    out = QueryNotifyPrint(color=False).update(available(site_name="Ev" + ESC + "[31mil"))
    assert ESC not in out and "Evil" in out


def test_profile_url_escapes_are_dropped():
    out = QueryNotifyPrint(color=False).update(
        claimed(url="http://example.com/test" + ESC + "]0;pwned\x07")
    )
    assert ESC not in out and "\x07" not in out


def test_error_text_from_a_page_is_sanitised():
    """checking.py builds the error text from the page it got back."""
    out = QueryNotifyPrint(color=False).update(unknown("Reason" + ESC + "[2J"))
    assert ESC not in out
    assert "Type error: Reason" in out


def test_username_is_sanitised_in_the_start_line(monkeypatch):
    """The username comes from the command line or an input file, and is
    printed before anything else in the run."""
    captured = _capture_print(monkeypatch)
    QueryNotifyPrint(color=False).start("bob" + ESC + "[2J")
    assert captured
    assert ESC not in captured[0]
    assert "bob" in captured[0]


def test_warning_info_and_success_are_sanitised(monkeypatch):
    captured = _capture_print(monkeypatch)
    n = QueryNotifyPrint(color=False)
    n.warning("w" + ESC + "[2J")
    n.info("i" + ESC + "[2J")
    n.success("s" + ESC + "[2J")
    n.warning("w", advice="a" + ESC + "[2J")

    assert captured
    assert not any(ESC in line for line in captured)


def test_enrich_line_is_sanitised(monkeypatch):
    captured = _capture_print(monkeypatch)
    monkeypatch.setattr(sys.stdout, "write", lambda s: captured.append(("write", s)))
    QueryNotifyPrint(color=False).enrich("VK: http://vk.com/x" + ESC + "[2J")

    assert not any(ESC in str(part) for part in captured)
