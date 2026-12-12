from maigret.maigret import browse_found_accounts
from maigret.result import MaigretCheckResult, MaigretCheckStatus


def _entry(site, url, status):
    return {
        'url_user': url,
        'status': MaigretCheckResult('user', site, url, status),
    }


def test_browse_found_accounts_opens_only_claimed_urls():
    results = {
        'GitHub': _entry('GitHub', 'https://github.com/user', MaigretCheckStatus.CLAIMED),
        'VK': _entry('VK', 'https://vk.com/user', MaigretCheckStatus.AVAILABLE),
        'Steam': _entry('Steam', 'https://steam.example/user', MaigretCheckStatus.UNKNOWN),
        'Reddit': _entry('Reddit', 'https://reddit.com/user', MaigretCheckStatus.CLAIMED),
    }
    opened = []

    count = browse_found_accounts(results, opener=opened.append)

    assert count == 2
    assert opened == ['https://github.com/user', 'https://reddit.com/user']


def test_browse_found_accounts_skips_entries_without_status_or_url():
    results = {
        'NoStatus': {'url_user': 'https://example.com/user'},
        'NoUrl': {
            'url_user': '',
            'status': MaigretCheckResult('user', 'NoUrl', '', MaigretCheckStatus.CLAIMED),
        },
    }
    opened = []

    assert browse_found_accounts(results, opener=opened.append) == 0
    assert opened == []
