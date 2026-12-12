"""Reports must survive extracted profile values that are not plain strings."""
import pytest

from maigret.report import (
    filter_supposed_data,
    generate_markdown_report,
    generate_report_context,
    save_html_report,
)
from maigret.result import MaigretCheckResult, MaigretCheckStatus
from maigret.utils import enrich_link_str


def _results(ids_data):
    status = MaigretCheckResult(
        "bob",
        "Site",
        "https://site.example/bob",
        MaigretCheckStatus.CLAIMED,
        ids_data=ids_data,
        tags=["photo"],
    )
    return {
        "Site": {
            "status": status,
            "url_main": "https://site.example",
            "url_user": "https://site.example/bob",
            "http_status": 200,
        }
    }


@pytest.mark.parametrize(
    "value", [5, 0, 3.5, True, None, {"a": 1}, ["x", 2]], ids=repr
)
def test_enrich_link_str_accepts_non_strings(value):
    result = enrich_link_str(value)
    assert isinstance(result, str)
    if value is None:
        assert result == ""
    else:
        assert str(value) in result or ", " in result


def test_html_report_with_numeric_and_empty_values(tmp_path):
    ctx = generate_report_context(
        [("bob", "username", _results({"followers": 5, "bio": None, "extra": {"k": 1}}))]
    )
    out = tmp_path / "report.html"
    save_html_report(str(out), ctx)
    html = out.read_text(encoding="utf-8")
    assert "Followers" in html or "followers" in html
    assert ">5<" in html.replace(" ", "").replace("\n", "")


def test_supposed_data_drops_empty_values():
    data = {
        "fullname": ["", "Bob"],
        "gender": None,
        "location": "",
        "age": 30,
        "other": "x",
    }
    assert filter_supposed_data(data) == {"Fullname": "Bob", "Age": 30}


def test_supposed_data_keeps_zero_age():
    assert filter_supposed_data({"age": 0}) == {"Age": 0}


def test_markdown_skips_empty_values_and_flattens_lists():
    ctx = generate_report_context(
        [
            (
                "bob",
                "username",
                _results({"fullname": ["Bob A", "Bob B"], "gender": None, "bio": ""}),
            )
        ]
    )
    md = generate_markdown_report(ctx)
    assert "- Fullname: Bob A; Bob B" in md
    assert "\\[" not in md
    assert "None" not in md
    assert "Bio" not in md
