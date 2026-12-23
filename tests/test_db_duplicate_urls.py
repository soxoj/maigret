"""Two enabled entries with the same profile URL scan the same page twice and
list the account twice in every report."""

import collections
import re

from maigret.sites import MaigretDatabase

# Pairs that share a URL on purpose or are still waiting for a live check:
# the "by id" entries look up a different identifier, and the others redirect
# or block the plain probe, so neither can be picked over the other offline.
KNOWN_SHARED = {
    "https://d3.ru/user/{username}/posts",
    "https://app.airnfts.com/creators/{username}",
    "https://steamidfinder.com/lookup/{username}",
    "https://steamid.uk/profile/{username}",
}


def _normalized(site):
    url = site.url.replace("{urlMain}", site.url_main or "")
    url = url.replace("{urlSubpath}", getattr(site, "url_subpath", "") or "")
    url = re.sub(r"(?<!:)/{2,}", "/", url)
    url = url.replace("http://", "https://", 1).replace("://www.", "://", 1)
    return url.rstrip("/").lower()


def test_no_two_enabled_sites_share_a_profile_url():
    db = MaigretDatabase().load_from_path("maigret/resources/data.json")
    groups = collections.defaultdict(list)
    for site in db.sites:
        if not site.disabled:
            groups[_normalized(site)].append(site.name)
    known = {u.lower() for u in KNOWN_SHARED}
    duplicates = {
        url: names
        for url, names in groups.items()
        if len(names) > 1 and url not in known
    }
    assert not duplicates, duplicates


# Tuna's claimed name "bob" is shorter than its own regexCheck allows and no
# 4+ character account has been confirmed for it yet.
UNCONFIRMED_CLAIMED = {"Tuna"}


def test_probe_usernames_pass_the_sites_own_regex_check():
    """A username the site's regexCheck rejects is skipped before any request,
    so a self-check built on it never exercises the site."""

    db = MaigretDatabase().load_from_path("maigret/resources/data.json")
    wrong = []
    for site in db.sites:
        if site.disabled or not site.regex_check:
            continue
        for field in ("username_claimed", "username_unclaimed"):
            value = getattr(site, field, None)
            if not value or (field == "username_claimed" and site.name in UNCONFIRMED_CLAIMED):
                continue
            if re.search(site.regex_check, value) is None:
                wrong.append((site.name, field, value))
    assert not wrong, wrong
