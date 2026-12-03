"""extract_usernames from socid_extractor results."""

import logging

from maigret.utils import extract_usernames


def _logger():
    return logging.getLogger("extract-usernames-test")


def test_single_username_field_is_accepted():
    assert extract_usernames({"profile_username": "bob"}, _logger()) == ["bob"]


def test_non_username_fields_are_ignored():
    info = {"name": "Bob", "followers": "10", "uid": "123"}
    assert extract_usernames(info, _logger()) == []


def test_urls_and_emails_are_rejected(caplog):
    info = {"profile_username": "https://example.com/bob", "nick_username": "bob@example.com"}
    with caplog.at_level(logging.DEBUG, logger="extract-usernames-test"):
        assert extract_usernames(info, _logger()) == []
    assert "Rejected non-username value" in caplog.text


def test_serialized_username_list_is_expanded():
    info = {"other_usernames": "['alice', 'bob']"}
    assert extract_usernames(info, _logger()) == ["alice", "bob"]


def test_usernames_list_items_are_validated(caplog):
    info = {"other_usernames": "['alice', 'https://spam.example/x']"}
    with caplog.at_level(logging.DEBUG, logger="extract-usernames-test"):
        assert extract_usernames(info, _logger()) == ["alice"]
    assert "Rejected non-username item" in caplog.text


def test_unparsable_usernames_value_warns_and_is_skipped(caplog):
    info = {"other_usernames": "not-a-python-list"}
    with caplog.at_level(logging.WARNING, logger="extract-usernames-test"):
        assert extract_usernames(info, _logger()) == []
    assert caplog.text != ""


def test_usernames_scalar_value_is_not_a_list():
    info = {"other_usernames": "'just-a-string'"}
    assert extract_usernames(info, _logger()) == []


def test_multiple_fields_collect_in_order():
    info = {
        "profile_username": "first",
        "nickname_username": "second",
        "other_usernames": "['third']",
    }
    assert extract_usernames(info, _logger()) == ["first", "second", "third"]
