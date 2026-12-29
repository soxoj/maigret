import time
from types import SimpleNamespace

import pytest

from maigret.checking import _page_names_user, get_confidence


def site(check_type, presense_strs=(), absence_strs=(), similar_search=False):
    return SimpleNamespace(
        check_type=check_type,
        presense_strs=list(presense_strs),
        absence_strs=list(absence_strs),
        similar_search=similar_search,
    )


@pytest.mark.parametrize(
    "s, status, has_data, expected",
    [
        (site("status_code"), 200, True, "high"),
        (site("message", ["profile"], ["not found"]), 200, False, "high"),
        (site("message", ["profile"]), 200, False, "medium"),
        (site("response_url", ["profile"]), 200, False, "medium"),
        (site("response_url", ["profile"], ["not found"]), 200, False, "medium"),
        (site("message", ["profile"], ["not found"]), 403, False, "low"),
        (site("message", ["profile"], ["not found"], True), 200, False, "low"),
        (site("message", [], ["not found"]), 200, False, "low"),
        (site("status_code"), 200, False, "low"),
        (site("status_code", ["profile"], ["not found"]), 200, False, "low"),
        (site("response_url"), 200, False, "low"),
        (site("message", ["profile"], ["not found"]), None, False, "low"),
    ],
)
def test_get_confidence(s, status, has_data, expected):
    assert get_confidence(s, status, has_data) == expected


@pytest.mark.parametrize(
    "html, expected",
    [
        ("<html><title>soxoj | Codewars</title></html>", True),
        ("<html><title>Soxoj&#39;s profile</title></html>", True),
        ('{"displayname":"Soxoj"}', True),
        # a login wall that echoes the request in a link
        ('<html><title>Sign Up</title><a href="/login?goto=soxoj">', False),
        ("<html><body>soxoj</body></html>", False),
        ("<html><title>soxoj2 | Codewars</title></html>", False),
        ('{"error":"not found"}', False),
        ("", False),
    ],
)
def test_page_names_user(html, expected):
    assert _page_names_user(html, "soxoj") is expected


def test_named_user_lifts_a_bare_status_code_to_medium():
    s = site("status_code")
    assert get_confidence(s, 200, False, "<title>soxoj</title>", "soxoj") == "medium"
    assert get_confidence(s, 404, False, "<title>soxoj</title>", "soxoj") == "low"


def test_title_without_a_closing_tag():
    started = time.perf_counter()
    assert _page_names_user("<html>" + "<title>" * 100000, "alice") is False
    assert _page_names_user("<html>" + "<title " * 100000, "alice") is False
    assert time.perf_counter() - started < 1
    assert _page_names_user("<html><TITLE lang=en>\nAlice </Title>", "alice") is True
