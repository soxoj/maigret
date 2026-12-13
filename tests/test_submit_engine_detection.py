import logging
from contextlib import ExitStack
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from maigret.sites import MaigretDatabase
from maigret.submit import Submitter


@pytest.mark.asyncio
async def test_dialog_passes_mainpage_not_profile_url_to_engine_detection(settings):
    # dialog() derives url_mainpage = scheme://netloc; detect_known_engine
    # stores its url_mainpage argument as the new site's urlMain, which the
    # engine's {urlMain} check-URL template expands from. Handing it the full
    # profile URL bakes the profile path into urlMain and into every check URL
    # generated from it.
    args = MagicMock(cookie_file="", proxy=None, verbose=False)
    submitter = Submitter(
        MaigretDatabase(), settings, logging.getLogger("test_logger"), args
    )
    spy = AsyncMock(return_value=([], ""))
    with ExitStack() as stack:
        stack.enter_context(
            patch.object(submitter, 'detect_known_engine', new=spy)
        )
        stack.enter_context(
            patch.object(
                submitter, 'extract_username_dialog',
                new=MagicMock(return_value="claimed"),
            )
        )
        stack.enter_context(
            patch.object(
                submitter, 'check_features_manually',
                new=AsyncMock(
                    return_value=(
                        ["profile"], ["not found"], "Found", "unclaimed", 200, 404
                    )
                ),
            )
        )
        stack.enter_context(
            patch.object(
                submitter, 'site_self_check',
                new=AsyncMock(return_value={"disabled": False}),
            )
        )
        with patch('builtins.input', side_effect=['', '', '']):
            result = await submitter.dialog("https://example.com/u/claimed", None)

    assert result is True
    assert spy.call_args.args[0] == "https://example.com/u/claimed"
    assert spy.call_args.args[1] == "https://example.com"
    await submitter.close()


@pytest.mark.asyncio
async def test_detected_engine_site_takes_url_main_from_mainpage(
    test_db, settings
):
    # Pin the intended semantics: with the mainpage URL the generated site's
    # url_main is the site root, and the name is the domain.
    args = MagicMock(cookie_file="", proxy=None)
    submitter = Submitter(test_db, settings, logging.getLogger("t"), args)
    with ExitStack() as stack:
        stack.enter_context(
            patch.object(
                submitter,
                'get_html_response_to_compare',
                new=AsyncMock(
                    return_value=(
                        '<meta name="generator" content="Discourse 3.0">', 200
                    )
                ),
            )
        )
        stack.enter_context(
            patch.object(
                submitter, 'extract_username_dialog',
                new=MagicMock(return_value="adam"),
            )
        )
        with patch('builtins.input', return_value=''):
            sites, _ = await submitter.detect_known_engine(
                "https://devforum.zoom.us/u/adam",
                "https://devforum.zoom.us",
                session=MagicMock(),
                follow_redirects=False,
                headers=None,
            )

    assert sites
    assert sites[0].url_main == "https://devforum.zoom.us"
    assert sites[0].name == "devforum.zoom.us"
    await submitter.close()
