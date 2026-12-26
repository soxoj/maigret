from typing import Dict, Optional

from maigret import errors
from maigret.errors import CheckError


def detect_error_page(
    html_text: str,
    status_code: int,
    fail_flags: Optional[Dict[str, str]] = None,
    ignore_403: bool = False,
) -> Optional[CheckError]:
    """Classify a response as an error condition.

    Three signals, checked in order:
      1. Site-specific failure markers (``fail_flags`` substring match).
      2. Generic provider / bot-protection wording (``errors.detect``).
      3. HTTP status — 202 bot-challenge interstitials, 403 (unless
         suppressed), 401 auth, 407 proxy auth, 429 rate limit, 451 legal
         block, 999 (LinkedIn anti-bot), and >=500 server.

    A refused or challenged request is never evidence that the username is
    free or claimed: without an error here the caller falls through to the
    checkType branch, where any non-2xx code means AVAILABLE (a silent false
    negative) and HTTP 202 means CLAIMED on status_code sites (a false
    positive).
    """
    if fail_flags and html_text:
        for flag, msg in fail_flags.items():
            if flag in html_text:
                return CheckError("Site-specific", msg)

    err = errors.detect(html_text)
    if err:
        return err

    if status_code == 202:
        # HTTP 202 Accepted does not carry a rendered profile page; WAFs and
        # CDNs (e.g. AWS WAF JS challenge, SiteGround SG-CDN, PoW challenges)
        # answer 202 on every path for challenged clients. Falling through to
        # the checkType branch turned every username into CLAIMED on
        # status_code sites (such as Strikingly and dorisday.net/forum).
        return CheckError("Bot protection", "202 status code")

    if status_code == 403 and not ignore_403:
        return CheckError("Access denied", f"403 status code, {errors.PROXY_RECOMMENDATION}")
    if status_code == 401:
        return CheckError("Login required", "401 status code")
    if status_code == 407:
        # The proxy itself refused the request. Reading it as "no such user"
        # blamed the site for a credentials problem on the user's side.
        return CheckError("Proxy", "407 proxy authentication required")
    if status_code == 429:
        return CheckError("Rate limited", "429 status code")
    if status_code == 451:
        # Blocked for legal reasons (geo or court order): the page says
        # nothing about whether the account exists.
        return CheckError("Access denied", "451 unavailable for legal reasons")
    if status_code == 999:
        # LinkedIn's "Request denied", served to blocked clients for existing
        # and non-existing profiles alike. Falling through to the checkType
        # branch turned every profile into AVAILABLE, so a blocked client was
        # told that williamhgates has no LinkedIn. "We could not check" is the
        # honest answer here; the cost is that a blocked IP now sees an error
        # instead of a confident wrong "Not found!".
        return CheckError("Access denied", "999 status code")
    if status_code >= 500:
        return CheckError("Server", f"{status_code} status code")
    return None
