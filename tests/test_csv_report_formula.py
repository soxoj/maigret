"""Report cells must not be evaluated as spreadsheet formulas.

The username column is whatever was scanned and the other columns carry text
taken from the sites, so a report opened in Excel or Sheets could run a cell
that starts with "=". Each such cell is written as literal text.
"""

import csv
import io

import pytest

from maigret.report import generate_csv_report
from maigret.result import MaigretCheckStatus


class _Status:
    status = MaigretCheckStatus.CLAIMED
    error = None
    context = None


RESULTS = {
    "ExampleSite": {
        "status": _Status(),
        "url_main": "https://example.invalid",
        "url_user": "https://example.invalid/u/alice",
        "http_status": 200,
    }
}


def _rows(username, results=RESULTS):
    buf = io.StringIO()
    generate_csv_report(username, results, buf)
    return list(csv.reader(io.StringIO(buf.getvalue())))


@pytest.mark.parametrize(
    "username",
    [
        '=HYPERLINK("http://example.invalid/","click")',
        "=1+1",
        "+1",
        "-1",
        "@SUM(A1)",
        "\tTAB",
        "\rCR",
    ],
)
def test_formula_shaped_username_is_written_as_text(username):
    rows = _rows(username)
    cell = rows[1][0]
    assert cell == "'" + username
    # The leading apostrophe is the only change: the name is still readable.
    assert cell[1:] == username


def test_ordinary_values_are_unchanged():
    rows = _rows("alice")
    assert rows[1] == [
        "alice",
        "ExampleSite",
        "https://example.invalid",
        "https://example.invalid/u/alice",
        "Claimed",
        "200",
        "",
    ]


def test_extracted_text_is_neutralised_too():
    results = {
        "ExampleSite": {
            "status": _Status(),
            "url_main": "https://example.invalid",
            "url_user": '=HYPERLINK("http://example.invalid/")',
            "http_status": 200,
        }
    }
    rows = _rows("alice", results)
    assert rows[1][3] == '\'=HYPERLINK("http://example.invalid/")'


def test_numeric_status_code_is_not_touched():
    rows = _rows("alice")
    assert rows[1][5] == "200"
