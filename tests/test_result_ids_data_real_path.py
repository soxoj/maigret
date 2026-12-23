"""ids_data assigned after the check must still belong to the result.

The constructor copies what it is given, but the checker fills ids_data in
later, straight from the extractor's return value
(``result.ids_data = extracted_ids_data`` in process_site_result), and the
mutation pass appends to it. This drives that real path instead of the
constructor.
"""

import logging

from maigret import checking
from maigret.result import MaigretCheckStatus
from maigret.sites import MaigretSite


def make_site(**overrides):
    data = {
        "urlMain": "https://site.example",
        "url": "https://site.example/{username}",
        "checkType": "status_code",
        "presenseStrs": [],
    }
    data.update(overrides)
    site = MaigretSite("Fixture", data)
    site.stats = {}
    return site


def run_check(monkeypatch, extracted):
    monkeypatch.setattr(checking, "extract_ids_data", lambda *a, **k: extracted)
    results_info = {
        "username": "user",
        "parsing_enabled": True,
        "url_user": "https://site.example/user",
        "url_probe": "https://site.example/user",
    }
    response = ("<html>user profile</html>", 200, None)
    results_info = checking.process_site_result(
        response, None, logging.getLogger("test"), results_info, make_site()
    )
    return results_info["status"]


def test_check_result_claims_the_profile(monkeypatch):
    # guards the fixture itself: without a claimed result the rest proves nothing
    result = run_check(monkeypatch, {"links": ["https://site.example/user"]})

    assert result.status == MaigretCheckStatus.CLAIMED


def test_ids_data_assigned_by_the_checker_is_copied(monkeypatch):
    extracted = {"links": ["https://site.example/user"]}

    result = run_check(monkeypatch, extracted)
    extracted["links"].append("https://site.example/other")
    extracted["website"] = "https://site.example"

    assert result.ids_data == {"links": ["https://site.example/user"]}
    assert result.json()["ids"] == {"links": ["https://site.example/user"]}
