import logging
from contextlib import ExitStack
from typing import Tuple
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from maigret.sites import MaigretDatabase
from maigret.submit import Submitter


async def run_dialog(settings, save_answer) -> Tuple[bool, Submitter]:
    args = MagicMock(cookie_file="", proxy=None, verbose=False)
    submitter = Submitter(
        MaigretDatabase(), settings, logging.getLogger("test_logger"), args
    )
    with ExitStack() as stack:
        stack.enter_context(
            patch.object(
                submitter, 'detect_known_engine',
                new=AsyncMock(return_value=([], "")),
            )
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
        # Inputs: save prompt, site name, tags. Name/tags left at defaults.
        with patch('builtins.input', side_effect=[save_answer, '', '']):
            result = await submitter.dialog("https://example.com/claimed", None)
    return result, submitter


@pytest.mark.asyncio
async def test_save_prompt_accepts_yes(settings):
    # "yes" is the natural affirmative at a [Yn] prompt; it must save.
    result, submitter = await run_dialog(settings, 'yes')
    assert result is True
    assert len(submitter.db.sites) == 1
    assert submitter.added_site.name == submitter.db.sites[0].name
    await submitter.close()


@pytest.mark.asyncio
async def test_save_prompt_accepts_y(settings):
    result, submitter = await run_dialog(settings, 'y')
    assert result is True
    assert len(submitter.db.sites) == 1
    await submitter.close()


@pytest.mark.asyncio
async def test_save_prompt_accepts_enter_as_default_yes(settings):
    result, submitter = await run_dialog(settings, '')
    assert result is True
    assert len(submitter.db.sites) == 1
    await submitter.close()


@pytest.mark.asyncio
async def test_save_prompt_declines_n(settings):
    result, submitter = await run_dialog(settings, 'n')
    assert result is False
    assert len(submitter.db.sites) == 0
    await submitter.close()


@pytest.mark.asyncio
async def test_save_prompt_declines_no(settings):
    result, submitter = await run_dialog(settings, 'no')
    assert result is False
    assert len(submitter.db.sites) == 0
    await submitter.close()


@pytest.mark.asyncio
async def test_save_prompt_declines_unrecognized_input(settings):
    # Saving writes the database file, so anything that is not an explicit
    # affirmative must keep declining, as before.
    result, submitter = await run_dialog(settings, 'maybe')
    assert result is False
    assert len(submitter.db.sites) == 0
    await submitter.close()
