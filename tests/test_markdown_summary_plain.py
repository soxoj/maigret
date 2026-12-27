"""The Markdown summary must not let a username or an extracted ID change the layout.

The summary line is built from the searched usernames and from IDs found on
profiles. It was written without escaping, so a name such as
"[click](http://example.com)" became a link and "<b>" became HTML when the
report was rendered.
"""

from maigret.report import generate_markdown_report, generate_report_context
from maigret.result import MaigretCheckResult, MaigretCheckStatus
from maigret.sites import MaigretSite

BT = chr(96)


def summary_of(context):
    out = generate_markdown_report(context)
    return out[out.index('## Summary') : out.index('## Accounts found')]


def claimed(username, ids_usernames=None):
    status = MaigretCheckResult(
        username,
        'Example',
        'https://example.com/' + username,
        MaigretCheckStatus.CLAIMED,
    )
    return {
        'status': status,
        'site': MaigretSite('Example', {'urlMain': 'https://example.com/'}),
        'url_user': 'https://example.com/' + username,
        'ids_usernames': ids_usernames or {},
    }


def test_summary_escapes_markdown_in_searched_username():
    names = [
        '[click](http://example.com)',
        'x<b>y',
        'p' + BT + 'q' + BT + 'r',
        'back' + chr(92) + 'slash',
    ]
    summary = summary_of(generate_report_context([(n, 'username', {}) for n in names]))

    assert '\\[click\\](http://example.com)' in summary
    assert 'x\\<b>y' in summary
    assert 'p\\' + BT + 'q\\' + BT + 'r' in summary
    assert 'back' + chr(92) * 2 + 'slash' in summary


def test_summary_escapes_markdown_in_other_ids():
    results = {
        'Example': claimed(
            'alice',
            {'[id](http://example.com)': 'username', '<i>bob</i>': 'gaia_id'},
        )
    }
    summary = summary_of(generate_report_context([('alice', 'username', results)]))

    assert "Found target's other IDs:" in summary
    assert '\\[id\\](http://example.com)' in summary
    assert '\\<i>bob\\</i> (gaia_id)' in summary


def test_summary_keeps_plain_text_as_it_was():
    brief = (
        "Search by username john_doe returned 2 accounts. "
        "Found target's other IDs: jane.doe. Extended info extracted from 1 accounts."
    )
    summary = summary_of({'username': 'john_doe', 'brief': brief, 'results': []})
    assert brief in summary
