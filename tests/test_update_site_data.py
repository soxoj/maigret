import sys

import pytest

from utils.update_site_data import get_step_rank, rotate_zero_ranks


@pytest.mark.parametrize(
    "rank,expected",
    [
        (1, "1"),
        (3, "3"),
        (11, "50"),
        (999, "1K"),
        (100000, "100K"),
        (0, "100M"),
        (sys.maxsize, "100M"),
        # beyond the largest known step: clamp instead of IndexError
        (200000001, "100M"),
    ],
)
def test_get_step_rank(rank, expected):
    assert get_step_rank(rank) == expected


def _site(name, rank):
    return (name, rank)


def test_rotate_zero_ranks_moves_zeros_to_the_end():
    sites = [_site("a", 0), _site("b", 5), _site("c", 0), _site("d", 1)]
    assert rotate_zero_ranks(sites) == [
        _site("b", 5),
        _site("d", 1),
        _site("a", 0),
        _site("c", 0),
    ]


def test_rotate_zero_ranks_all_zero_terminates():
    sites = [_site("a", 0), _site("b", 0)]
    assert rotate_zero_ranks(sites) == sites


def test_rotate_zero_ranks_empty():
    assert rotate_zero_ranks([]) == []


def test_fetch_majestic_million_uses_a_timeout(monkeypatch):
    from utils import update_site_data

    calls = {}

    class FakeResponse:
        text = "GlobalRank,TldRank,Domain\n1,1,example.com\n"

        def raise_for_status(self):
            pass

    def fake_get(url, **kwargs):
        calls.update(kwargs)
        return FakeResponse()

    monkeypatch.setattr(update_site_data.requests, "get", fake_get)

    ranks = update_site_data.fetch_majestic_million()

    assert calls.get("timeout") is not None
    assert ranks == {"example.com": 1}
