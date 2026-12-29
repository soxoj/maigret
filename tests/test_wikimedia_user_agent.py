"""Wikimedia rejects api.php requests that carry a browser User-Agent."""

import pytest

WIKIMEDIA_API_SITES = ("Wikipedia", "ar.wikinews.org", "ar.wikiquote.org")


@pytest.mark.parametrize("name", WIKIMEDIA_API_SITES)
def test_wikimedia_checks_identify_maigret(default_db, name):
    """Site headers are applied over the default browser User-Agent."""
    headers = default_db.sites_dict[name].headers
    assert headers["User-Agent"] == "maigret (+https://github.com/soxoj/maigret)"
