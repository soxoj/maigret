"""A profile link to a name the site's regexCheck accepts must give that name
back: detect_username() is how links found on other profiles turn into new
usernames to search, and how --parse reads a pasted URL."""

import re

from maigret.sites import MaigretDatabase
from maigret.utils import quote_username


def _profile_url(site, username):
    url = site.url.replace("{urlMain}", site.url_main or "")
    url = url.replace("{urlSubpath}", getattr(site, "url_subpath", "") or "")
    return url.replace("{username}", quote_username(username))


def test_profile_links_give_back_names_the_regex_check_accepts():
    """The regexCheck is matched against the username with re.search, but
    inside the profile link regexp ^ and $ anchor the whole URL. An expression
    like '^a$|^b$' therefore can never match its second branch in a link."""
    db = MaigretDatabase().load_from_path("maigret/resources/data.json")
    missed = []
    for site in db.sites:
        if not site.regex_check or "{username}" not in getattr(site, "url", ""):
            continue
        for field in ("username_claimed", "username_unclaimed"):
            name = getattr(site, field, None)
            if not name or re.search(site.regex_check, name) is None:
                continue
            # A name stored already percent-encoded is encoded once more in
            # the link, so it can't come back unchanged.
            if quote_username(name) != name:
                continue
            url = _profile_url(site, name)
            links = [url]
            if url.endswith(name):
                links.append(url + "/")
            for link in links:
                if site.detect_username(link) != name:
                    missed.append((site.name, link))
    assert not missed, missed


def test_qq_links_with_five_to_ten_digit_numbers():
    db = MaigretDatabase().load_from_path("maigret/resources/data.json")
    site = db.sites_dict["QQ"]

    for number in ("10001", "123456789", "1234567890"):
        for link in (
            f"https://user.qzone.qq.com/{number}",
            f"https://user.qzone.qq.com/{number}/",
        ):
            assert site.extract_id_from_url(link) == (number, "qq_id"), link

    assert site.extract_id_from_url("https://user.qzone.qq.com/4234567890") is None
    assert site.extract_id_from_url("https://user.qzone.qq.com/1234") is None
