import asyncio
import copy
import json
import re
import os
import logging
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

from aiohttp import ClientSession, ClientTimeout, TCPConnector
from colorama import Fore, Style

from .activation import import_aiohttp_cookies
from .errors import detect
from .settings import Settings
from .sites import MaigretDatabase, MaigretEngine, MaigretSite
from .utils import get_random_user_agent
from .checking import (
    SimpleAiohttpChecker,
    site_self_check,
    normalize_proxy_scheme,
    PYTHON_SOCKS_TRANSPORT,
)
from .utils import get_match_ratio, generate_random_username

# Same default as the --dns-resolver flag. Every submit-mode request reads the
# setting through dns_resolver_from_args, so the flag is honored on all platforms.
DEFAULT_DNS_RESOLVER = "async"


def dns_resolver_from_args(args) -> str:
    """Return the --dns-resolver choice, or the flag's default when args lack it."""
    return getattr(args, "dns_resolver", None) or DEFAULT_DNS_RESOLVER


class _CompareResponse(tuple):
    """(html, status) pair that also carries the fallback checker's CheckError.

    It unpacks exactly like the plain tuple callers and tests expect, so the
    reason a fallback request failed can travel up to the dialog message.
    """

    error = None

    def __new__(cls, html, status, error=None):
        response = super().__new__(cls, (html, status))
        response.error = error
        return response


def _describe_check_error(error) -> str:
    """Render a CheckError as "type: desc", skipping an empty part."""
    if not error:
        return ""
    parts = [str(part) for part in (error.type, error.desc) if part]
    return ": ".join(parts)


def _failed_response_message(*responses) -> str:
    """Explain a failed submit fetch, naming each distinct fallback error."""
    failure = "Failed to retrieve HTTP response"
    reasons: List[str] = []
    for response in responses:
        if response[0] is None:
            reason = _describe_check_error(getattr(response, "error", None))
            if reason and reason not in reasons:
                reasons.append(reason)
    if reasons:
        failure = f"{failure}: {'; '.join(reasons)}"
    return failure


class Submitter:
    HEADERS = {
        "User-Agent": get_random_user_agent(),
    }

    SEPARATORS = "\"'\n"

    TOP_FEATURES = 5
    # Fallback when neither --timeout nor settings supply a usable number.
    DEFAULT_REQUEST_TIMEOUT = 30
    URL_RE = re.compile(r"https?://(www\.)?")

    def __init__(self, db: MaigretDatabase, settings: Settings, logger, args):
        self.settings = settings
        self.args = args
        self.db = db
        self.logger = logger

        from aiohttp_socks import ProxyConnector

        # Same python_socks scheme constraint as SimpleAiohttpChecker: socks5h
        # is rejected outright, so --submit through a SOCKS proxy would crash
        # without this. See issue #2955.
        proxy = normalize_proxy_scheme(self.args.proxy, PYTHON_SOCKS_TRANSPORT)
        cookie_jar = None
        if args.cookie_file:
            if not os.path.exists(args.cookie_file):
                logger.error(f"Cookie file {args.cookie_file} does not exist!")
            else:
                cookie_jar = import_aiohttp_cookies(args.cookie_file)

        from aiohttp import ThreadedResolver
        resolver = (
            ThreadedResolver() if dns_resolver_from_args(self.args) == "threaded" else None
        )
        ssl_context = __import__('ssl').create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = __import__('ssl').CERT_NONE
        if proxy:
            connector = (
                ProxyConnector.from_url(proxy, resolver=resolver)
                if resolver
                else ProxyConnector.from_url(proxy)
            )
        else:
            connector = (
                TCPConnector(ssl=ssl_context, resolver=resolver)
                if resolver
                else TCPConnector(ssl=ssl_context)
            )
        self.session = ClientSession(
            connector=connector,
            trust_env=True,
            cookie_jar=cookie_jar,
            timeout=ClientTimeout(total=self.request_timeout()),
        )

    def request_timeout(self) -> float:
        """The per-request timeout for the requests --submit makes itself.

        Submit mode builds its own session instead of going through
        checking.py, so --timeout has to be applied here as well. Without it a
        single unresponsive site blocks the dialog indefinitely.
        """
        for candidate in (
            getattr(self.args, "timeout", None),
            getattr(self.settings, "timeout", None),
        ):
            # args is a MagicMock in tests and a Namespace in real use; only a
            # real positive number means anything here.
            if isinstance(candidate, (int, float)) and not isinstance(candidate, bool) and candidate > 0:
                return float(candidate)
        return float(self.DEFAULT_REQUEST_TIMEOUT)

    async def close(self):
        await self.session.close()

    async def site_self_check(self, site, semaphore, silent=False):
        # Call the general function from the checking.py
        changes = await site_self_check(
            site=site,
            logger=self.logger,
            semaphore=semaphore,
            db=self.db,
            silent=silent,
            proxy=self.args.proxy,
            cookies=self.args.cookie_file,
            # Don't skip errors in submit mode - we need check both false positives/true negatives
            skip_errors=False,
            cloudflare_bypass=getattr(self, 'cloudflare_bypass', None),
            dns_resolver=dns_resolver_from_args(self.args),
        )
        return changes

    def reload_site(self, site: MaigretSite) -> MaigretSite:
        """Return the entry as it will be read back from the saved database."""
        saved = MaigretSite(site.name, copy.deepcopy(site.strip_engine_data().json))
        if saved.engine:
            saved.update_from_engine(self.db.engines_dict[saved.engine])
        return saved

    def generate_additional_fields_dialog(self, engine: MaigretEngine, dialog):
        fields = {}
        if 'urlSubpath' in engine.site.get('url', ''):
            msg = (
                'Detected engine suppose additional URL subpath using (/forum/, /blog/, etc). '
                'Enter in manually if it exists: '
            )
            subpath = input(msg).strip('/')
            if subpath:
                fields['urlSubpath'] = f'/{subpath}'
        return fields

    async def detect_known_engine(
        self, url_exists, url_mainpage, session, follow_redirects, headers
    ) -> Tuple[List[MaigretSite], str]:

        session = session or self.session
        resp_text, _ = await self.get_html_response_to_compare(
            url_exists,
            session,
            follow_redirects,
            headers,
            timeout=self.request_timeout(),
        )

        for engine in self.db.engines:
            strs_to_check = engine.__dict__.get("presenseStrs")
            if strs_to_check and resp_text:
                all_strs_in_response = True
                for s in strs_to_check:
                    if s not in resp_text:
                        all_strs_in_response = False
                sites = []
                if all_strs_in_response:
                    engine_name = engine.__dict__.get("name")

                    print(f"Detected engine {engine_name} for site {url_mainpage}")

                    usernames_to_check = self.settings.supposed_usernames
                    supposed_username = self.extract_username_dialog(url_exists)
                    if supposed_username:
                        usernames_to_check = [supposed_username] + usernames_to_check

                    add_fields = self.generate_additional_fields_dialog(
                        engine, url_exists
                    )

                    for u in usernames_to_check:
                        site_data = {
                            "urlMain": url_mainpage,
                            "name": url_mainpage.split("//")[1].split("/")[0],
                            "engine": engine_name,
                            "usernameClaimed": u,
                            "usernameUnclaimed": "noonewouldeverusethis7",
                            **add_fields,
                        }
                        self.logger.info(site_data)

                        maigret_site = MaigretSite(
                            url_mainpage.split("/")[-1], site_data
                        )
                        maigret_site.update_from_engine(
                            self.db.engines_dict[engine_name]
                        )
                        sites.append(maigret_site)

                    return sites, resp_text

        return [], resp_text

    @staticmethod
    def extract_username_dialog(url):
        url_parts = url.rstrip("/").split("/")
        # The last path segment is the supposed username; drop any query
        # string or fragment that came along with the pasted URL.
        supposed_username = url_parts[-1].split("?", 1)[0].split("#", 1)[0].strip('@')
        entered_username = input(
            f"{Fore.GREEN}[?] Is \"{supposed_username}\" a valid username? If not, write it manually: {Style.RESET_ALL}"
        )
        return entered_username if entered_username else supposed_username

    @classmethod
    async def get_html_response_to_compare(
        cls,
        url: str,
        session: Optional[ClientSession] = None,
        redirects=False,
        headers: Optional[Dict] = None,
        logger=None,
        proxy=None,
        cookie_file=None,
        dns_resolver=DEFAULT_DNS_RESOLVER,
        timeout=30,
    ) -> Tuple[Optional[str], Optional[int]]:
        headers = headers or cls.HEADERS

        if session is not None:
            try:
                async with session.get(
                    url, allow_redirects=redirects, headers=headers
                ) as response:
                    try:
                        html_response = await response.text(encoding='utf-8')
                    except UnicodeDecodeError:
                        try:
                            html_response = await response.text(encoding='latin1')
                        except UnicodeDecodeError:
                            html_response = await response.text(errors='ignore')
                    return html_response, response.status
            except (asyncio.TimeoutError, TimeoutError):
                # The session ran out of --timeout (#3738). Retrying through
                # SimpleAiohttpChecker would wait its own 30s, so let it surface.
                raise
            except Exception as e:
                log = logger or logging.getLogger("maigret")
                log.debug(f"Request via session failed for {url}: {e}, trying SimpleAiohttpChecker")

        return await cls._get_html_with_simple_checker(
            url,
            redirects=redirects,
            headers=headers,
            logger=logger,
            proxy=proxy,
            cookie_file=cookie_file,
            dns_resolver=dns_resolver,
            timeout=timeout,
        )

    @classmethod
    async def _get_html_with_simple_checker(
        cls,
        url: str,
        redirects=False,
        headers: Optional[Dict] = None,
        logger=None,
        proxy=None,
        cookie_file=None,
        dns_resolver=DEFAULT_DNS_RESOLVER,
        timeout=30,
    ) -> Tuple[Optional[str], Optional[int]]:
        cookie_jar = None
        if cookie_file and os.path.exists(cookie_file):
            cookie_jar = import_aiohttp_cookies(cookie_file)

        checker = SimpleAiohttpChecker(
            logger=logger or logging.getLogger("maigret"),
            proxy=proxy,
            cookie_jar=cookie_jar,
            dns_resolver=dns_resolver,
        )
        checker.prepare(
            url=url,
            headers=headers,
            allow_redirects=redirects,
            timeout=timeout,
            method='get',
        )
        html_response, status, err = await checker.check()
        if status == 0 or err:
            return _CompareResponse(None, status, err)
        return html_response, status

    async def check_features_manually(
        self,
        username: str,
        url_exists: str,
        cookie_filename="",
        session: Optional[ClientSession] = None,
        follow_redirects=False,
        headers: Optional[dict] = None,
    ) -> Tuple[
        Optional[List[str]], Optional[List[str]], str, str, Optional[int], Optional[int]
    ]:

        random_username = generate_random_username()
        username_in_url = re.compile(re.escape(username), re.IGNORECASE)
        if not username or not username_in_url.search(url_exists):
            # Without the name in the URL both requests would fetch the same
            # page and the comparison would be of a page against itself.
            return (
                None,
                None,
                f'The username "{username}" is not in the URL {url_exists}',
                random_username,
                None,
                None,
            )
        # Replace only the username: the rest of the URL can be case-sensitive.
        url_of_non_existing_account = username_in_url.sub(
            lambda _: random_username, url_exists
        )

        cookie_file = cookie_filename or getattr(self.args, "cookie_file", None)
        proxy = getattr(self.args, "proxy", None)
        dns_resolver = dns_resolver_from_args(self.args)

        # A session handed in by the caller is closed here, also when a request
        # fails. self.session belongs to the Submitter and is closed by
        # Submitter.close(): closing it halfway through the dialog would leave
        # everything that runs later holding a dead session.
        close_session = session is not None
        session = session or self.session
        timeout = self.request_timeout()
        try:
            first_response = await self.get_html_response_to_compare(
                url_exists,
                session=session,
                redirects=follow_redirects,
                headers=headers,
                logger=self.logger,
                proxy=proxy,
                cookie_file=cookie_file,
                dns_resolver=dns_resolver,
                timeout=timeout,
            )
            first_html_response, first_status = first_response
            second_response = await self.get_html_response_to_compare(
                url_of_non_existing_account,
                session=session,
                redirects=follow_redirects,
                headers=headers,
                logger=self.logger,
                proxy=proxy,
                cookie_file=cookie_file,
                dns_resolver=dns_resolver,
                timeout=timeout,
            )
            second_html_response, second_status = second_response
        except Exception as e:
            self.logger.error(
                f"Error while getting HTTP response for username {username}: {e}",
                exc_info=True,
            )
            return None, None, str(e), random_username, None, None
        finally:
            if close_session:
                await session.close()

        if first_html_response is None or second_html_response is None:
            return (
                None,
                None,
                _failed_response_message(first_response, second_response),
                random_username,
                first_status,
                second_status,
            )

        self.logger.info(f"URL with existing account: {url_exists}")
        self.logger.info(
            f"HTTP response status for URL with existing account: {first_status}"
        )
        self.logger.info(
            f"HTTP response length URL with existing account: {len(first_html_response)}"
        )
        self.logger.debug(first_html_response)

        self.logger.info(f"URL with existing account: {url_of_non_existing_account}")
        self.logger.info(
            f"HTTP response status for URL with non-existing account: {second_status}"
        )
        self.logger.info(
            f"HTTP response length URL with non-existing account: {len(second_html_response)}"
        )
        self.logger.debug(second_html_response)

        # Check local submit challenge markers alongside detect()
        local_challenge = (
            "/cdn-cgi/challenge-platform" in first_html_response
            or "\t\t\t\tnow: " in first_html_response
            or "Sorry, you have been blocked" in first_html_response
            or "/cdn-cgi/challenge-platform" in second_html_response
            or "\t\t\t\tnow: " in second_html_response
            or "Sorry, you have been blocked" in second_html_response
        )
        err = detect(first_html_response) or detect(second_html_response)
        if local_challenge or err:
            err_msg = (
                "Cloudflare detected, skipping"
                if local_challenge
                else f"{err.desc or err.type} detected, skipping"
            )
            self.logger.info(err_msg)
            return (
                None,
                None,
                err_msg,
                random_username,
                first_status,
                second_status,
            )

        tokens_a = set(re.split(f'[{self.SEPARATORS}]', first_html_response))
        tokens_b = set(re.split(f'[{self.SEPARATORS}]', second_html_response))

        a_minus_b: List[str] = [x.strip('\\') for x in tokens_a.difference(tokens_b)]
        b_minus_a: List[str] = [x.strip('\\') for x in tokens_b.difference(tokens_a)]

        # Filter out strings containing usernames
        a_minus_b = [s for s in a_minus_b if username.lower() not in s.lower()]
        b_minus_a = [s for s in b_minus_a if random_username.lower() not in s.lower()]

        def filter_tokens(token: str, html_response: str) -> bool:
            is_in_html = token in html_response
            is_long_str = len(token) >= 50
            is_number = re.match(r'^\d\.?\d+$', token) or re.match(r'^:\d+$', token)
            is_whitelisted_number = token in ['200', '404', '403']

            return not (
                is_in_html or is_long_str or (is_number and not is_whitelisted_number)
            )

        a_minus_b = list(
            filter(lambda t: filter_tokens(t, second_html_response), a_minus_b)
        )
        b_minus_a = list(
            filter(lambda t: filter_tokens(t, first_html_response), b_minus_a)
        )

        if len(a_minus_b) == len(b_minus_a) == 0:
            if (
                first_status is not None
                and second_status is not None
                and 200 <= first_status < 300
                and second_status >= 400
            ):
                return (
                    None,
                    None,
                    "Found",
                    random_username,
                    first_status,
                    second_status,
                )
            return (
                None,
                None,
                "HTTP responses for pages with existing and non-existing accounts are the same",
                random_username,
                first_status,
                second_status,
            )

        match_fun = get_match_ratio(self.settings.presence_strings)

        presence_list = sorted(a_minus_b, key=match_fun, reverse=True)[
            : self.TOP_FEATURES
        ]
        absence_list = sorted(b_minus_a, key=match_fun, reverse=True)[
            : self.TOP_FEATURES
        ]

        self.logger.info(f"Detected presence features: {presence_list}")
        self.logger.info(f"Detected absence features: {absence_list}")

        return (
            presence_list,
            absence_list,
            "Found",
            random_username,
            first_status,
            second_status,
        )

    async def add_site(self, site):
        sem = asyncio.Semaphore(1)
        print(
            f"{Fore.BLUE}{Style.BRIGHT}[*] Adding site {site.name}, let's check it...{Style.RESET_ALL}"
        )

        result = await self.site_self_check(site, sem)
        if result["disabled"]:
            print(f"Checks failed for {site.name}, please, verify them manually.")
            return {
                "valid": False,
                "reason": "checks_failed",
            }

        while True:
            print("\nAvailable fields to edit:")
            editable_fields = {
                '1': 'name',
                '2': 'tags',
                '3': 'url',
                '4': 'url_main',
                '5': 'username_claimed',
                '6': 'username_unclaimed',
                '7': 'presense_strs',
                '8': 'absence_strs',
                '9': 'url_probe',
            }

            for num, field in editable_fields.items():
                current_value = getattr(site, field, "")
                print(f"{num}. {field} (current: {current_value})")

            print("0. finish editing")
            print("10. reject and block domain")
            print("11. invalid params, remove")

            choice = input("\nSelect field number to edit (0-9): ").strip()

            if choice == '0':
                break

            if choice == '10':
                return {
                    "valid": False,
                    "reason": "manual block",
                }

            if choice == '11':
                return {
                    "valid": False,
                    "reason": "remove",
                }

            if choice in editable_fields:
                field = editable_fields[choice]
                current_value = getattr(site, field, "")
                new_value = input(
                    f"Enter new value for {field} (current: {current_value}): "
                ).strip()

                if new_value and field in ['tags', 'presense_strs', 'absence_strs']:
                    new_value = [  # type: ignore[assignment]
                        item.strip() for item in new_value.split(',') if item.strip()
                    ]

                if new_value:
                    setattr(site, field, new_value)
                    print(f"Updated {field} to: {new_value}")

        self.logger.info(site.json)
        self.db.update_site(site)
        return {
            "valid": True,
        }

    async def dialog(self, url_exists, cookie_file):
        """
        An implementation of the submit mode:
        - User provides a URL of a existing social media account
        - Maigret tries to detect the site engine and understand how to check
          for account presence with HTTP responses analysis
        - If detection succeeds, Maigret generates a new site entry/replace old one in the database
        """
        old_site = None
        additional_options_enabled = self.logger.level in (
            logging.DEBUG,
            logging.WARNING,
        )

        domain_raw = self.URL_RE.sub("", url_exists).strip().strip("/")
        domain_raw = domain_raw.split("/")[0]
        self.logger.info('Domain is %s', domain_raw)

        # check for existence
        domain_re = re.compile(
            r'://(www\.)?' + re.escape(domain_raw) + r'(/|$)'
        )
        matched_sites = list(
            filter(
                # match them apart, the url of an engine entry starts with "{urlMain}"
                lambda x: domain_re.search(x.url_main) or domain_re.search(x.url),
                self.db.sites,
            )
        )

        url_probe = None
        url_probe_edited = False

        if matched_sites:
            print(
                f"{Fore.YELLOW}[!] Sites with domain \"{domain_raw}\" already exists in the Maigret database!{Style.RESET_ALL}"
            )

            site_status = lambda s: "(disabled)" if s.disabled else ""
            url_block = lambda s: f"\n\t{s.url_main}\n\t{s.url}"
            print(
                "\n".join(
                    [
                        f"{site.name} {site_status(site)}{url_block(site)}"
                        for site in matched_sites
                    ]
                )
            )

            answer = (
                input(
                    f"{Fore.GREEN}[?] Do you want to continue? [yN] {Style.RESET_ALL}"
                )
                .lower()
                .strip()
            )
            # Default is no; proceed only on an explicit affirmative,
            # since continuing may overwrite an existing site entry.
            if answer not in ('y', 'yes'):
                return False

            site_names = [site.name for site in matched_sites]
            site_name = (
                input(
                    f"{Fore.GREEN}[?] Which site do you want to update in case of success? 1st by default. [{', '.join(site_names)}] {Style.RESET_ALL}"
                )
                or matched_sites[0].name
            )
            old_site = next(
                (site for site in matched_sites if site.name == site_name), None
            )
            if old_site is None:
                print(
                    f'{Fore.RED}[!] Site "{site_name}" not found in the matched list. Proceeding without updating an existing site.{Style.RESET_ALL}'
                )
            else:
                print(
                    f'{Fore.GREEN}[+] We will update site "{old_site.name}" in case of success.{Style.RESET_ALL}'
                )
                if old_site.url_probe:
                    url_probe = old_site.url_probe
                    print(
                        f"{Fore.BLUE}[*] Existing site uses urlProbe: {url_probe}{Style.RESET_ALL}"
                    )
                    edit_probe = input(
                        f"{Fore.GREEN}[?] Keep or update urlProbe? (Press Enter to keep, or enter new urlProbe): {Style.RESET_ALL}"
                    ).strip()
                    if edit_probe:
                        url_probe = edit_probe
                        url_probe_edited = True

                if old_site.activation:
                    print(
                        f"{Fore.YELLOW}[!] Existing site has custom activation rules. "
                        f"Activation token/credential handling is provider-specific and will be preserved.{Style.RESET_ALL}"
                    )

        parsed = urlparse(url_exists)
        url_mainpage = f"{parsed.scheme}://{parsed.netloc}"

        # headers update
        custom_headers = dict(self.HEADERS)
        while additional_options_enabled:
            header_key = input(
                f'{Fore.GREEN}[?] Specify custom header if you need or just press Enter to skip. Header name: {Style.RESET_ALL}'
            )
            if not header_key:
                break
            header_value = input(f'{Fore.GREEN}[?] Header value: {Style.RESET_ALL}')
            custom_headers[header_key.strip()] = header_value.strip()

        # redirects settings update
        redirects = False
        if additional_options_enabled:
            redirects = (
                'y'
                in input(
                    f'{Fore.GREEN}[?] Should we do redirects automatically? [yN] {Style.RESET_ALL}'
                ).lower()
            )

        print('Detecting site engine, please wait...')
        sites: List[MaigretSite] = []
        try:
            sites, _ = await self.detect_known_engine(
                url_exists,
                url_mainpage,
                session=None,
                follow_redirects=redirects,
                headers=custom_headers,
            )
        except KeyboardInterrupt:
            print('Engine detect process is interrupted.')

        if not sites:
            print("Unable to detect site engine, lets generate checking features")

            supposed_username = self.extract_username_dialog(url_exists)
            self.logger.info(f"Supposed username: {supposed_username}")

            # check it here and suggest to enable / auto-enable redirects
            (
                presence_list,
                absence_list,
                status,
                non_exist_username,
                claimed_status,
                unclaimed_status,
            ) = await self.check_features_manually(
                username=supposed_username,
                url_exists=url_exists,
                cookie_filename=cookie_file,
                follow_redirects=redirects,
                headers=custom_headers,
            )

            if status == "Found":
                status_code_check = (
                    claimed_status is not None
                    and unclaimed_status is not None
                    and 200 <= claimed_status < 300
                    and unclaimed_status >= 400
                )
                site_data = {
                    "url": url_exists.replace(supposed_username, '{username}'),
                    "urlMain": url_mainpage,
                    "usernameClaimed": supposed_username,
                    "usernameUnclaimed": non_exist_username,
                    "headers": custom_headers,
                    "checkType": "status_code" if status_code_check else "message",
                }
                if status_code_check:
                    site_data["statusCode"] = claimed_status
                else:
                    site_data["absenceStrs"] = absence_list
                    site_data["presenseStrs"] = presence_list

                if url_probe:
                    site_data["urlProbe"] = url_probe

                self.logger.info(json.dumps(site_data, indent=4))

                if custom_headers != self.HEADERS:
                    site_data['headers'] = custom_headers

                site = MaigretSite(url_mainpage.split("/")[-1], site_data)
                sites.append(site)

            else:
                print(
                    f"{Fore.RED}[!] The check for site failed! Reason: {status}{Style.RESET_ALL}"
                )
                return False

        self.logger.debug(sites[0].__dict__)

        sem = asyncio.Semaphore(1)

        print(f"{Fore.GREEN}[*] Checking, please wait...{Style.RESET_ALL}")
        found = False
        chosen_site = None
        for s in sites:
            chosen_site = s
            result = await self.site_self_check(s, sem)
            if not result["disabled"]:
                found = True
                break

        assert chosen_site is not None, "No sites to check"

        if not found:
            print(
                f"{Fore.RED}[!] The check for site '{chosen_site.name}' failed!{Style.RESET_ALL}"
            )
            print(
                "Try to run this mode again and increase features count or choose others."
            )
            self.logger.debug(json.dumps(chosen_site.json))
            return False
        else:
            answer = (
                input(
                    f"{Fore.GREEN}[?] Site {chosen_site.name} successfully checked. Do you want to save it in the Maigret DB? [Yn] {Style.RESET_ALL}"
                )
                .lower()
                .strip()
            )
            # Default is yes; decline on anything that is not an explicit
            # affirmative, since saving writes the database file.
            if answer not in ('', 'y', 'yes'):
                return False

        if self.args.verbose:
            self.logger.info(
                "Verbose mode is enabled, additional settings are available"
            )
            source = input(
                f"{Fore.GREEN}[?] Name the source site if it is mirror: {Style.RESET_ALL}"
            )
            if source:
                chosen_site.source = source

        default_site_name = old_site.name if old_site else chosen_site.name
        new_name = (
            input(
                f"{Fore.GREEN}[?] Change site name if you want [{default_site_name}]: {Style.RESET_ALL}"
            )
            or default_site_name
        )
        if new_name != default_site_name:
            if old_site and any(s.name == new_name for s in self.db.sites):
                print(
                    f'{Fore.RED}[!] Site "{new_name}" already exists, keeping the name "{default_site_name}".{Style.RESET_ALL}'
                )
                new_name = default_site_name
            else:
                self.logger.info(f"New site name is {new_name}")
                chosen_site.name = new_name

        default_tags_str = ""
        if old_site:
            default_tags_str = f' [{", ".join(old_site.tags)}]'

        new_tags = input(
            f"{Fore.GREEN}[?] Site tags{default_tags_str}: {Style.RESET_ALL}"
        )
        if new_tags:
            chosen_site.tags = list(map(str.strip, new_tags.split(',')))
        elif old_site:
            chosen_site.tags = old_site.tags
        else:
            chosen_site.tags = []
        self.logger.info(f"Site tags are: {', '.join(chosen_site.tags)}")

        self.logger.info(chosen_site.json)
        stripped_site = chosen_site.strip_engine_data()
        self.logger.info(stripped_site.json)

        if (
            old_site
            and not url_probe_edited
            and old_site.engine
            and old_site.engine != chosen_site.engine
            and url_probe
            and chosen_site.url_probe == url_probe
        ):
            # The kept urlProbe came from the previous engine, which this
            # update drops, so do not carry it over to the new check.
            old_engine_probe = (old_site.engine_obj.site or {}).get('urlProbe') if old_site.engine_obj else None
            if old_engine_probe == url_probe:
                chosen_site.url_probe = None

        if old_site:
            # Update old site with new values and log changes
            fields_to_check = {
                'url': 'URL',
                'url_main': 'Main URL',
                'username_claimed': 'Username claimed',
                'username_unclaimed': 'Username unclaimed',
                'check_type': 'Check type',
                'presense_strs': 'Presence strings',
                'absence_strs': 'Absence strings',
                'tags': 'Tags',
                'source': 'Source',
                'headers': 'Headers',
                'url_probe': 'urlProbe',
            }

            # stripped_site has no url or checkType if they belong to the engine.
            # Take the full values below, saving the database strips them again.
            if old_site.engine != chosen_site.engine:
                # drop what the previous engine added to the entry
                old_site.__dict__ = old_site.strip_engine_data().__dict__
            if old_site.engine or chosen_site.engine:
                old_site.engine = chosen_site.engine
                old_site.engine_obj = chosen_site.engine_obj
                old_site.url_subpath = chosen_site.url_subpath

            for field, display_name in fields_to_check.items():
                old_value = getattr(old_site, field, None)
                new_value = getattr(chosen_site, field, None)
                if field == 'tags' and not new_tags:
                    continue
                if field == 'source' and not new_value:
                    continue
                if str(old_value) != str(new_value):
                    print(
                        f"{Fore.YELLOW}[*] '{display_name}' updated: {Fore.RED}{old_value} {Fore.YELLOW}to {Fore.GREEN}{new_value}{Style.RESET_ALL}"
                    )
                old_site.__dict__[field] = new_value

            if hasattr(stripped_site, 'status_code') and stripped_site.status_code:
                old_site.status_code = stripped_site.status_code
            if new_name != old_site.name:
                for site in self.db.sites:
                    if site.source == old_site.name:
                        site.source = new_name
                old_site.name = new_name

        # update the site
        final_site = old_site if old_site else stripped_site
        if old_site and old_site.disabled:
            # Only the new values were checked so far. The entry also keeps old
            # ones (regexCheck, errors, engine...), so check it as a whole.
            final_site = self.reload_site(old_site)
            result = await self.site_self_check(final_site, sem, silent=True)
            if result["issues"]:
                print(
                    f"{Fore.RED}[!] Site stays disabled, the updated entry did not pass the check: {'; '.join(result['issues'])}{Style.RESET_ALL}"
                )
            else:
                print(f"{Fore.YELLOW}[*] Site enabled{Style.RESET_ALL}")
                final_site.disabled = False
        self.db.update_site(final_site)

        return True
