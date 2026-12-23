"""A failed activation is an error, not a silent "not found".

When a site answers with the activation marks, the check cannot decide the
username until a token or cookie has been minted, and the activation is the
only thing that can produce it. If that activation fails, the pre-activation
response is not evidence either way: matching it reported the username as
missing. See issue #3323.
"""

from unittest.mock import Mock

import pytest

from maigret import checking
from maigret.checking import check_site_for_username
from maigret.result import MaigretCheckStatus
from maigret.sites import MaigretSite


class _ActivationChecker:
    """A checker whose only answer asks for an activation token."""

    proxy = None
    headers = {}
    allow_redirects = True
    timeout = 5
    method = 'get'
    payload = None
    encoding = None
    url = 'https://twitter.com/alice'

    def prepare(self, **kwargs):
        pass

    async def check(self):
        return 'please activate', 200, None


def _site():
    return MaigretSite(
        'Activating',
        {
            'url': 'https://twitter.com/{username}',
            'urlMain': 'https://twitter.com/',
            'activation': {'method': 'twitter', 'marks': ['please activate']},
            'headers': {'accept': 'text/html'},
        },
    )


@pytest.mark.asyncio
async def test_failed_activation_is_reported_as_an_error(monkeypatch):
    class _FailingActivator:
        async def twitter(self, *args, **kwargs):
            raise ValueError('no guest token in response')

    monkeypatch.setattr(checking, 'ParsingActivator', _FailingActivator)

    options = {
        'parsing': False,
        'cookie_jar': None,
        'forced': True,
        'id_type': 'username',
        'timeout': 3,
        'proxy': None,
        'checkers': {'': _ActivationChecker()},
    }
    query_notify = Mock()

    _, result = await check_site_for_username(
        _site(), 'alice', options, Mock(), query_notify
    )

    status = result['status']
    assert status.status == MaigretCheckStatus.UNKNOWN
    assert status.error is not None
    assert status.error.type == 'Activation'
    assert 'no guest token' in str(status.error)
