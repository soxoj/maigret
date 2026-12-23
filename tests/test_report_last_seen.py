from maigret.report import generate_markdown_report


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
