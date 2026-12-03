import pytest

from utils.check_top_n import get_top_sites


def _sites():
    return {
        "A": {"alexaRank": 10},
        "B": {"alexaRank": 1},
        "C": {},  # no rank sorts last
    }


def test_get_top_sites_orders_by_rank():
    top = get_top_sites(_sites(), 2)
    assert [name for name, _ in top] == ["B", "A"]


def test_get_top_sites_rejects_negative_count():
    with pytest.raises(ValueError):
        get_top_sites(_sites(), -1)
