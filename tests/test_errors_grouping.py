"""Error grouping and solution lookup."""

from maigret.errors import CheckError, extract_and_group, solution_of
from maigret.result import MaigretCheckResult, MaigretCheckStatus


def _result(error=None):
    return MaigretCheckResult(
        username="u",
        status=MaigretCheckStatus.UNKNOWN,
        site_name="S",
        site_url_user="https://s.example/u",
        error=error,
    )


class TestSolutionOf:
    def test_known_type_has_a_solution(self):
        assert solution_of("Captcha") != ""

    def test_unknown_type_has_no_solution(self):
        assert solution_of("something-never-seen") == ""


class TestExtractAndGroup:
    def test_counts_errors_by_type(self):
        res = {
            "a": {"status": _result(CheckError("Captcha", "x"))},
            "b": {"status": _result(CheckError("Captcha", "y"))},
            "c": {"status": _result(CheckError("Access denied", "z"))},
        }
        counts = extract_and_group(res)
        assert [(c["err"], c["count"]) for c in counts] == [
            ("Captcha", 2),
            ("Access denied", 1),
        ]

    def test_sorted_by_count_descending(self):
        res = {
            "a": {"status": _result(CheckError("Access denied", "z"))},
            "b": {"status": _result(CheckError("Captcha", "x"))},
            "c": {"status": _result(CheckError("Captcha", "y"))},
        }
        counts = extract_and_group(res)
        assert counts[0]["err"] == "Captcha"

    def test_percentage_is_raw_not_rounded(self):
        # 8/267 = 2.996%: rounding here would trip the 3% importance
        # threshold downstream. The raw value must stay below it.
        res = {
            f"site{i}": {"status": _result(CheckError("Captcha", "x") if i < 8 else None)}
            for i in range(267)
        }
        counts = extract_and_group(res)
        assert counts[0]["perc"] < 3.0

    def test_entries_without_result_status_are_skipped(self):
        res = {
            "a": {"status": _result(CheckError("Captcha", "x"))},
            "b": {"status": "plain-string"},
            "c": {},
            "d": None,
        }
        counts = extract_and_group(res)
        assert [c["err"] for c in counts] == ["Captcha"]

    def test_results_without_error_are_skipped(self):
        res = {"a": {"status": _result(None)}}
        assert extract_and_group(res) == []

    def test_empty_results(self):
        assert extract_and_group({}) == []
