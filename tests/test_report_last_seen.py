from maigret.report import generate_markdown_report, generate_report_context
from maigret.result import MaigretCheckResult, MaigretCheckStatus


def test_markdown_last_seen_does_not_treat_bare_time_as_date():
    context = {
        "username": "test",
        "results": [
            (
                "test",
                "username",
                {
                    "Github": {
                        "found": True,
                        "ids_data": {"last_online": "2024-12-01"},
                    },
                    "Gitlab": {
                        "found": True,
                        "ids_data": {"last_online": "10:30"},
                    },
                },
            )
        ],
    }

    out = generate_markdown_report(context)

    assert "**Last seen:** 2024-12-01" in out


def _results_with_created_at(*created_ats):
    results = {}
    for i, created_at in enumerate(created_ats):
        status = MaigretCheckResult(
            username="alice",
            site_name=f"Site{i}",
            site_url_user=f"https://site{i}.example/alice",
            status=MaigretCheckStatus.CLAIMED,
            ids_data={"created_at": created_at},
        )
        results[f"Site{i}"] = {
            "username": "alice",
            "parsing_enabled": True,
            "url_main": f"https://site{i}.example/",
            "url_user": f"https://site{i}.example/alice",
            "status": status,
            "http_status": 200,
            "is_similar": False,
            "rank": 1,
            "found": True,
            "ids_data": status.ids_data,
        }
    return [("alice", "username", results)]


def test_report_context_first_seen_ignores_year_less_dates():
    for dates in (("2015-01-01", "5 May"), ("5 May", "2015-01-01")):
        context = generate_report_context(_results_with_created_at(*dates))
        assert context["first_seen"] == "2015-01-01", dates
