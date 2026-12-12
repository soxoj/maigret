"""The JSON report must survive a real scan result.

The scan keeps bookkeeping on each per-site result that a report has no use
for: the aiohttp CookieJar of the run, the prepared checker and its future.
One of them is not JSON-serializable, so a report written from a run that used
--cookies-jar-file crashed after the whole scan had finished.
"""

import io
import json
import sys

from aiohttp import CookieJar

from maigret.report import generate_json_report
from maigret.result import MaigretCheckResult, MaigretCheckStatus
from maigret.sites import MaigretSite


def make_result(site=None, cookies=None, rank=sys.maxsize):
    """One claimed site result, shaped like checking.make_site_result's output."""
    if site is None:
        site = MaigretSite(
            'GitHub',
            {'urlMain': 'https://github.com/', 'url': 'https://github.com/{username}'},
        )
    result = {
        'username': 'test',
        'url_main': 'https://github.com/',
        'url_user': 'https://github.com/test',
        'url_probe': 'https://github.com/test',
        'http_status': 200,
        'is_similar': False,
        'parsing_enabled': True,
        'rank': rank,
        'status': MaigretCheckResult(
            'test', 'GitHub', 'https://github.com/test', MaigretCheckStatus.CLAIMED
        ),
        'future': object(),
        'checker': object(),
    }
    if site is not None:
        result['site'] = site
    if cookies is not None:
        result['cookies'] = cookies
    return result


async def cookie_jar_with_a_cookie():
    jar = CookieJar()
    jar.update_cookies({'session': 'abc'})
    return jar


async def test_json_report_serializes_a_result_that_carries_a_cookie_jar():
    """A run with --cookies-jar-file must still produce its JSON report."""
    jar = await cookie_jar_with_a_cookie()
    results = {'GitHub': make_result(cookies=jar)}

    simple = io.StringIO()
    generate_json_report('test', results, simple, 'simple')
    assert list(json.loads(simple.getvalue())) == ['GitHub']

    ndjson = io.StringIO()
    generate_json_report('test', results, ndjson, 'ndjson')
    assert json.loads(ndjson.getvalue())['sitename'] == 'GitHub'


async def test_json_report_omits_the_scan_bookkeeping_fields():
    jar = await cookie_jar_with_a_cookie()
    results = {'GitHub': make_result(cookies=jar)}

    out = io.StringIO()
    generate_json_report('test', results, out, 'ndjson')
    exported = json.loads(out.getvalue())

    assert 'cookies' not in exported
    assert 'future' not in exported
    assert 'checker' not in exported


async def test_json_report_reports_an_unknown_rank_as_null():
    """sys.maxsize is the sort key of an unranked site, not a rank."""
    out = io.StringIO()
    generate_json_report('test', {'GitHub': make_result()}, out, 'ndjson')

    assert json.loads(out.getvalue())['rank'] is None


async def test_json_report_keeps_a_real_rank():
    out = io.StringIO()
    generate_json_report('test', {'GitHub': make_result(rank=133)}, out, 'ndjson')

    assert json.loads(out.getvalue())['rank'] == 133


async def test_json_report_tolerates_a_result_without_a_site_object():
    """The web interface streams results whose site entry can be missing."""
    result = make_result()
    del result['site']

    out = io.StringIO()
    generate_json_report('test', {'GitHub': result}, out, 'simple')

    assert list(json.loads(out.getvalue())) == ['GitHub']
