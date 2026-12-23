"""A check result must own the containers it is given.

``MaigretCheckResult`` used to keep the caller's list or dict by reference, so a
result changed under the caller's feet: tags aliased the site's own tag list,
keywords aliased the site's keyword list, and ids_data aliased the dict the
extractor returned. The ``tags`` argument also defaulted to a single shared
list, so every result built without tags appended to the same one.
"""

from maigret.result import MaigretCheckResult, MaigretCheckStatus


def make_result(**kwargs):
    return MaigretCheckResult(
        "user", "Site", "https://site.example/user", MaigretCheckStatus.CLAIMED, **kwargs
    )


def test_default_tags_are_not_shared_between_results():
    first = make_result()
    first.tags.append("leaked")

    second = make_result()

    assert second.tags == []


def test_result_tags_are_a_snapshot_of_the_site_tags():
    # checking.py passes tags=site.tags, and site.tags is edited during a run
    # (checking.py removes "unchecked" from it), so the result must not alias it.
    site_tags = ["photo"]
    result = make_result(tags=site_tags)

    site_tags.remove("photo")
    site_tags.append("unchecked")

    assert result.tags == ["photo"]


def test_mutating_result_tags_does_not_change_the_site_tags():
    site_tags = ["photo"]
    result = make_result(tags=site_tags)

    result.tags.append("extra")

    assert site_tags == ["photo"]


def test_result_keywords_are_a_snapshot_of_the_caller_list():
    site_keywords = ["admin"]
    result = make_result(keywords=site_keywords)

    site_keywords.append("login")

    assert result.keywords == ["admin"]


def test_mutating_result_keywords_does_not_change_the_caller_list():
    site_keywords = ["admin"]
    result = make_result(keywords=site_keywords)

    result.keywords.append("extra")

    assert site_keywords == ["admin"]


def test_result_ids_data_is_a_snapshot_of_the_caller_dict():
    extracted = {"links": ["https://site.example/user"]}
    result = make_result(ids_data=extracted)

    extracted["links"].append("https://site.example/other")
    extracted["website"] = "https://site.example"

    assert result.ids_data == {"links": ["https://site.example/user"]}
    assert result.json()["ids"] == {"links": ["https://site.example/user"]}


def test_result_without_ids_data_keeps_it_none():
    result = make_result()

    assert result.ids_data is None
    assert result.json()["ids"] == {}
