"""The web permute expansion must keep the queried usernames first."""

import asyncio

import maigret.web.app as web


def test_permuted_variants_come_after_the_queried_usernames(monkeypatch):
    searched = []

    async def fake_search(username, options, query_notify=None):
        searched.append(username)
        return {}

    monkeypatch.setattr(web, "maigret_search", fake_search)
    results = asyncio.run(
        web.search_multiple_usernames(["alice", "bob"], {"permute": True})
    )
    order = [r[0] for r in results]
    assert order[:2] == ["alice", "bob"]
    assert searched[:2] == ["alice", "bob"]
    # variants follow, and no name is searched twice
    assert len(order) == len(set(order))
    assert len(order) > 2


def test_permute_off_searches_only_the_queried_usernames(monkeypatch):
    searched = []

    async def fake_search(username, options, query_notify=None):
        searched.append(username)
        return {}

    monkeypatch.setattr(web, "maigret_search", fake_search)
    asyncio.run(web.search_multiple_usernames(["alice", "bob"], {"permute": False}))
    assert searched == ["alice", "bob"]
