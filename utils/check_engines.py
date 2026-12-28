#!/usr/bin/env python3
"""Maigret: Supported Site Listing with Alexa ranking and country tags
This module generates the listing of supported sites in file `SITES.md`
and pretty prints file with sites data.
"""
import asyncio
import json
import logging
from argparse import ArgumentParser, RawDescriptionHelpFormatter

import aiohttp
import alive_progress

from maigret.checking import site_self_check
from maigret.sites import MaigretDatabase, MaigretEngine, MaigretSite
from maigret.utils import CaseConverter

async def check_engine_of_site(site_name, sites_with_engines, session, url, markers, semaphore, logger):
    """Fetch a site's main page and report whether it shows an engine marker.

    Fetches through the session directly: the get_response helper this
    used to call no longer exists. A request failure is logged and
    skipped instead of aborting the whole engine sweep.
    """
    async with semaphore:
        try:
            async with session.get(url=url, allow_redirects=True, timeout=10) as response:
                html_text = await response.text()
        except Exception as e:
            logger.debug(f'{site_name}: main page request failed: {e}')
            return False

        if html_text and any(m in html_text for m in markers):
            sites_with_engines.append(site_name)
            return True
    return False


def drop_engine_fields(site, engine):
    """Remove the fields the engine defines before the engine fills them in.

    update_from_engine only supplies what an entry leaves out, so a site that
    carries its own checkType, url or markers keeps them and the entry is
    still checked the old way: the engine's rules are never tested, and the
    saved entry overrides the engine it was just assigned to.
    """
    for key in engine.site:
        field = CaseConverter.camel_to_snake(key)
        site.__dict__.pop(field, None)
        # Dropped values are not the entry's own statement any more, so the
        # engine's value is not reported as an override either.
        site.stated_fields.discard(field)
    return site


async def update_site_data(site_name, site_data, db, logger):
    """Self-check one site against the current checking API.

    The old call passed positional arguments for a site_self_check
    signature that no longer exists (name, data, logger, no_progressbar),
    so it could never run. Apply the reported "disabled" outcome to the
    site and log any issues.
    """
    # auto_disable: without it the check reports the issue but never the
    # disabled verdict, so a site that fails still got the engine saved.
    changes = await site_self_check(
        site_data, logger, asyncio.Semaphore(1), db, silent=True, auto_disable=True
    )
    for issue in changes.get("issues", []):
        logger.info(f'{site_name}: {issue}')
    if changes.get("disabled"):
        site_data.disabled = True


if __name__ == '__main__':
    parser = ArgumentParser(formatter_class=RawDescriptionHelpFormatter
                            )
    parser.add_argument("--base","-b", metavar="BASE_FILE",
                        dest="base_file", default="maigret/resources/data.json",
                        help="JSON file with sites data to update.")

    parser.add_argument('--engine', '-e', help='check only selected engine', type=str)

    args = parser.parse_args()

    log_level = logging.INFO
    logging.basicConfig(
        format='[%(filename)s:%(lineno)d] %(levelname)-3s  %(asctime)s %(message)s',
        datefmt='%H:%M:%S',
        level=log_level
    )
    logger = logging.getLogger('engines-check')
    logger.setLevel(log_level)


async def sweep(args, logger):
    db = MaigretDatabase()
    sites_subset = db.load_from_file(args.base_file).sites
    sites = {site.name: site for site in sites_subset}

    with open(args.base_file, "r", encoding="utf-8") as data_file:
        sites_info = json.load(data_file)
        engines = sites_info['engines']

    for engine_name, engine_data in engines.items():
        if args.engine and args.engine != engine_name:
            continue

        if not 'presenseStrs' in engine_data:
            print(f'No features to automatically detect sites on engine {engine_name}')
            continue

        engine_obj = MaigretEngine(engine_name, engine_data)

        # A connector needs a running loop, so the session is created inside the
        # one asyncio.run() makes rather than before it exists.
        sem = asyncio.Semaphore(100)
        tasks = []

        # check sites without engine if they look like sites on this engine
        new_engine_sites = []
        markers = engine_data.get('presenseStrs') or [engine_name]
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=False)) as session:
            for site_name, site_data in sites.items():
                if site_data.engine:
                    continue

                check_engine_coro = check_engine_of_site(
                    site_name, new_engine_sites, session, site_data.url_main, markers, sem, logger
                )
                future = asyncio.ensure_future(check_engine_coro)
                tasks.append(future)

            # progress bar
            with alive_progress.alive_bar(len(tasks), title='Checking sites') as progress:
                for f in asyncio.as_completed(tasks):
                    await f
                    progress()

        print(f'Total detected {len(new_engine_sites)} sites on engine {engine_name}')
        # dict with new found engine sites
        new_sites = {site_name: sites[site_name] for site_name in new_engine_sites}

        # update sites obj from engine
        for site_name, site in new_sites.items():
            site.request_future = None
            site.engine = engine_name
            drop_engine_fields(site, engine_obj)
            site.update_from_engine(engine_obj)


        tasks = []
        # for new_site_name, new_site_data in new_sites.items():
            # coro = update_site_data(new_site_name, new_site_data, new_sites, logger)
            # future = asyncio.ensure_future(coro)
            # tasks.append(future)

        # asyncio.gather(*tasks)
        for new_site_name, new_site_data in new_sites.items():
            coro = update_site_data(new_site_name, new_site_data, db, logger)
            await coro

        # A site that fails the check is left in the base exactly as it was:
        # the engine was only being tried on it. Done before any save, because
        # saving a good site writes the whole database, failed sites included.
        for new_site_name, new_site_data in new_sites.items():
            if new_site_data.disabled:
                db.update_site(MaigretSite(new_site_name, sites_info['sites'][new_site_name]))

        updated_sites_count = 0

        for s in new_sites:
            site = new_sites[s]
            site.request_future = None

            if site.disabled:
                print(f'{site.name} failed username checking of engine {engine_name}')
                continue

            site = site.strip_engine_data()

            db.update_site(site)
            updated_sites_count += 1
            db.save_to_file(args.base_file)

            print(f'Site "{s}": ' + json.dumps(site.json, indent=4))

        print(f'Updated total {updated_sites_count} sites!')
        print(f'Checking all sites on engine {engine_name}')


    print("\nFinished updating supported site listing!")



if __name__ == '__main__':
    asyncio.run(sweep(args, logger))
