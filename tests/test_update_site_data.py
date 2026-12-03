import sys

import pytest

from utils.update_site_data import get_step_rank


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
