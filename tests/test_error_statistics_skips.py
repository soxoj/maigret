"""An entry that was never requested must not count against the error rate.

A disabled entry, an entry that wants another identifier type, a name its
regexCheck rejects and a site with no gateway configured all end as ILLEGAL
before a request goes out. They were counted as errors and, worse, they sat in
the denominator, so the error percentages measured the composition of the run
instead of the network.

Two ordinary runs hit this:

- ``--use-disabled-sites`` puts every disabled entry into the results;
- any run by email, phone or vk_id where most entries are username-only fills
  the results with "Unsupported identifier type".

In both, a real systemic failure (a captcha wall or a bot check on a large
share of the sites that were actually requested) is diluted below the 3%
warning threshold and never reaches the user.
"""

from maigret.errors import (
    SKIPPED_ERROR_TYPES,
    extract_and_group,
    notify_about_errors,
)
from maigret.result import MaigretCheckResult, MaigretCheckStatus


def _result(status, error=None):
    return {'status': MaigretCheckResult('', '', '', status, error=error)}


def _run(skipped, captcha, clean):
    results = {}
    for i in range(skipped):
        results[f'skip{i}'] = _result(
            MaigretCheckStatus.ILLEGAL, CheckError('Check is disabled')
        )
    for i in range(captcha):
        results[f'captcha{i}'] = _result(
            MaigretCheckStatus.UNKNOWN, CheckError('Captcha')
        )
    for i in range(clean):
        results[f'ok{i}'] = _result(MaigretCheckStatus.CLAIMED)
    return results


from maigret.errors import CheckError  # noqa: E402  (used by _run)


def test_a_run_of_mostly_disabled_entries_still_reports_the_captcha_wall():
    # 8 captcha answers out of 270 results is 2.96%, below the 3% threshold, so
    # the old denominator hid a captcha wall on 40% of the sites requested.
    results = _run(skipped=250, captcha=8, clean=12)

    counts = {c['err']: c for c in extract_and_group(results)}
    assert counts['Captcha']['perc'] == 40.0

    warnings = [n for n in notify_about_errors(results, query_notify=None) if 'Captcha' in n[0]]
    assert warnings == [
        (
            'Too many errors of type "Captcha" (40.0%)',
            '!',
            'Try to switch to another ip address or to use service cookies',
        )
    ]


def test_an_identifier_type_mismatch_does_not_dilute_the_error_rate():
    # A run by email: 150 entries are username-only, 30 of the 50 requested
    # sites answer with a captcha.
    results = {}
    for i in range(150):
        results[f'type{i}'] = _result(
            MaigretCheckStatus.ILLEGAL, CheckError('Unsupported identifier type')
        )
    for i in range(30):
        results[f'captcha{i}'] = _result(
            MaigretCheckStatus.UNKNOWN, CheckError('Captcha')
        )
    for i in range(20):
        results[f'ok{i}'] = _result(MaigretCheckStatus.CLAIMED)

    counts = {c['err']: c for c in extract_and_group(results)}
    assert counts['Captcha']['perc'] == 60.0
    assert counts['Captcha']['count'] == 30


def test_skipped_entries_never_raise_the_warning_however_many_there_are():
    results = _run(skipped=99, captcha=0, clean=1)

    assert notify_about_errors(results, query_notify=None) == []


def test_a_run_with_nothing_checked_does_not_divide_by_zero():
    results = {}
    for i in range(20):
        results[f'skip{i}'] = _result(
            MaigretCheckStatus.ILLEGAL, CheckError('Check is disabled')
        )

    assert extract_and_group(results) == []
    assert notify_about_errors(results, query_notify=None, show_statistics=True) == []


def test_the_verbose_statistics_still_describe_what_the_run_was_made_of():
    # The skip share stays a share of the whole run: it explains the run, it is
    # not a failure rate.
    results = _run(skipped=25, captcha=0, clean=75)

    statistics = notify_about_errors(results, query_notify=None, show_statistics=True)
    assert ('Check is disabled: 25.0%', '!') in statistics


def test_every_skip_error_type_is_recognised():
    assert set(SKIPPED_ERROR_TYPES) == {
        'Check is disabled',
        'Unsupported identifier type',
        'Unsupported username format',
        'Skipped',
    }
