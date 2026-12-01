import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from maigret.sites import MaigretDatabase
from maigret.submit import Submitter


@pytest.mark.asyncio
async def test_check_features_manually_filters_colon_prefixed_numbers(settings):
    # Numeric noise must not become a detection feature. Pages do carry
    # colon-prefixed numbers as bare tokens: inline JS config assigns quoted
    # ports (`var api = ':8080';`), and the tokenizer splits on quotes, so
    # ":8080" lands in the token set. The filter tried to exclude those with
    # re.match(r':^\d+$', token), but that pattern anchors the match after a
    # literal colon and can never match anything.
    args = MagicMock(cookie_file="", proxy=None)
    submitter = Submitter(
        MaigretDatabase(), settings, logging.getLogger("test_logger"), args
    )

    claimed_html = (
        '<html><body><div class="profile"><span>Developer</span></div>'
        "<script>var api = ':8080';</script></body></html>"
    )
    unclaimed_html = (
        '<html><body><div class="missing">'
        '<span>Not Found</span></div></body></html>'
    )
    with patch.object(
        submitter,
        'get_html_response_to_compare',
        new=AsyncMock(side_effect=[(claimed_html, 200), (unclaimed_html, 200)]),
    ):
        presence_list, absence_list, status, _, _, _ = (
            await submitter.check_features_manually(
                username="claimed",
                url_exists="https://example.com/claimed",
                session=MagicMock(close=AsyncMock()),
            )
        )

    assert status == "Found"
    assert presence_list is not None
    assert absence_list is not None
    assert ":8080" not in presence_list
    assert "profile" in presence_list
    assert "missing" in absence_list
    await submitter.close()
