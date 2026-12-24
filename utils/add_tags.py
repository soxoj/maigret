#!/usr/bin/env python3
import random
import sys
from argparse import ArgumentParser, RawDescriptionHelpFormatter

from maigret.maigret import MaigretDatabase


def pick_site(db, name=None):
    """Pick a random site, optionally restricted to a name match.

    Returns None when the name matches nothing, so the caller can say so
    instead of dying on random.choice of an empty list.
    """
    if name:
        sites = list(db.ranked_sites_dict(names=[name]).values())
        if not sites:
            return None
        return random.choice(sites)
    return random.choice(db.sites)


def update_tags(site):
    tags = []
    if not site.tags:
        print(f'Site {site.name} doesn\'t have tags')
    else:
        tags = site.tags
        print(f'Site {site.name} tags: ' + ', '.join(tags))

    print(f'URL: {site.url_main}')

    # Split on commas alone: ", " is only the common case, and a bare ","
    # would otherwise glue tags together or leave stray spaces behind.
    # Sort for a stable order, so re-tagging does not scramble data.json.
    new_tags = {t.strip() for t in input('Enter new tags: ').split(',')}
    new_tags.discard('')
    if "disabled" in new_tags:
        new_tags.remove("disabled")
        site.disabled = True

    site.tags = sorted(new_tags)


if __name__ == '__main__':
    parser = ArgumentParser(formatter_class=RawDescriptionHelpFormatter
                            )
    parser.add_argument("--base","-b", metavar="BASE_FILE",
                        dest="base_file", default="maigret/resources/data.json",
                        help="JSON file with sites data to update.")
    parser.add_argument("--name", help="Name of site to check")

    args = parser.parse_args()

    db = MaigretDatabase()
    db.load_from_file(args.base_file).sites

    while True:
        site = pick_site(db, args.name)
        if site is None:
            print(f"No site matches --name {args.name!r}")
            sys.exit(1)

        if site.engine == 'uCoz':
            continue

        # if not 'in' in site.tags:
        #     continue

        update_tags(site)

        db.save_to_file(args.base_file)
