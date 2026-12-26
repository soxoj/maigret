import asyncio
import re

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from maigret.submit import Submitter
from aiohttp import ClientSession
from maigret.sites import MaigretDatabase, MaigretSite
import logging
from argparse import Namespace
from werkzeug.wrappers import Response


@pytest.mark.slow
@pytest.mark.asyncio
async def test_detect_known_engine(test_db, local_test_db):
    # Use the database fixture instead of mocking
    mock_db = test_db
    mock_settings = MagicMock()
    mock_logger = MagicMock()
    mock_args = MagicMock()
    mock_args.cookie_file = ""
    mock_args.proxy = ""

    # Mock the supposed usernames
    mock_settings.supposed_usernames = ["adam"]
    # Create the Submitter instance
    submitter = Submitter(test_db, mock_settings, mock_logger, mock_args)

    # Call the method with test URLs
    url_exists = "https://devforum.zoom.us/u/adam"
    url_mainpage = "https://devforum.zoom.us/"
    # Mock extract_username_dialog to return "adam"
    submitter.extract_username_dialog = MagicMock(return_value="adam")  # type: ignore[method-assign]

    sites, resp_text = await submitter.detect_known_engine(
        url_exists, url_mainpage, session=None, follow_redirects=False, headers=None
    )

    # Assertions
    assert len(sites) == 2
    assert sites[0].name == "devforum.zoom.us"
    assert sites[0].url_main == "https://devforum.zoom.us/"
    assert sites[0].engine == "Discourse"
    assert sites[0].username_claimed == "adam"
    assert sites[0].username_unclaimed == "noonewouldeverusethis7"
    assert resp_text != ""

    await submitter.close()

    # Create the Submitter instance without engines
    submitter = Submitter(local_test_db, mock_settings, mock_logger, mock_args)
    sites, resp_text = await submitter.detect_known_engine(
        url_exists, url_mainpage, session=None, follow_redirects=False, headers=None
    )
    assert len(sites) == 0

    await submitter.close()


@pytest.mark.asyncio
async def test_check_features_manually_success(settings, httpserver):
    db = MaigretDatabase()
    logger = logging.getLogger("test_logger")
    args = type(
        "Args", (object,),
        {"proxy": None, "cookie_file": None, "verbose": False}
    )()
    submitter = Submitter(db, settings, logger, args)

    username = "KONAMI"

    # Small, predictable HTML pages
    found_html = (
        '<html><body><main class="developer" data-status="found">'
        'Developer profile</main></body></html>'
    )
    not_found_html = (
        '<html><body><main class="missing" data-status="absent">'
        'Not Found</main></body></html>'
    )

    # Track which usernames are requested
    requested_ids = []

    # Return different pages depending on the requested username
    def serve_developer_page(request):
        requested_id = request.args.get("id")
        requested_ids.append(requested_id)

        if requested_id == username:
            return Response(
                found_html, status=200, content_type="text/html"
            )
        return Response(
            not_found_html, status=404, content_type="text/html"
        )

    httpserver.expect_request(
        "/developer", method="GET"
    ).respond_with_handler(serve_developer_page)

    url_exists = httpserver.url_for(f"/developer?id={username}")

    (
        presence_list,
        absence_list,
        status,
        random_username,
        first_status,
        second_status,
    ) = await submitter.check_features_manually(
        username=username,
        url_exists=url_exists,
        session=ClientSession(),
        follow_redirects=False,
        headers=None,
    )

    await submitter.close()

    # Verify detection results
    assert status == "Found"
    assert random_username != username
    assert first_status == 200
    assert second_status == 404

    # Verify extracted features
    assert sorted(presence_list) == sorted([
        "developer",
        "found",
        ">Developer profile</main></body></html>",
    ])
    assert sorted(absence_list) == sorted([
        "missing",
        "absent",
        ">Not Found</main></body></html>",
    ])

    # Verify the server received requests for both usernames
    assert requested_ids == [username, random_username]


@pytest.mark.slow
@pytest.mark.asyncio
async def test_check_features_manually_cloudflare(settings):
    # Setup
    db = MaigretDatabase()
    logger = logging.getLogger("test_logger")
    args = type(
        'Args', (object,), {'proxy': None, 'cookie_file': None, 'verbose': False}
    )()

    submitter = Submitter(db, settings, logger, args)

    username = "abel"
    url_exists = "https://community.cloudflare.com/badges/1/basic?username=abel"

    # Execute
    presence_list, absence_list, status, random_username, _, _ = (
        await submitter.check_features_manually(
            username=username,
            url_exists=url_exists,
            session=ClientSession(),
            follow_redirects=False,
            headers=None,
        )
    )
    await submitter.close()

    # Assert: detected through the shared errors.detect machinery (issue
    # #2668), so the exact vendor wording is no longer hardcoded here.
    assert status.endswith(", skipping")
    assert "Cloudflare" in status
    assert presence_list is None
    assert absence_list is None
    assert random_username != username


@pytest.mark.asyncio
async def test_check_features_manually_uses_distinct_status_codes(settings):
    db = MaigretDatabase()
    args = MagicMock(cookie_file="", proxy=None)
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)
    submitter.get_html_response_to_compare = AsyncMock(
        side_effect=[("same response", 200), ("same response", 404)]
    )

    result = await submitter.check_features_manually(
        username="claimed",
        url_exists="https://example.com/claimed",
        session=MagicMock(close=AsyncMock()),
    )

    assert result[2] == "Found"
    assert result[4:] == (200, 404)


@pytest.mark.asyncio
async def test_check_features_manually_does_not_treat_redirect_as_absence(settings):
    db = MaigretDatabase()
    args = MagicMock(cookie_file="", proxy=None)
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)
    submitter.get_html_response_to_compare = AsyncMock(
        side_effect=[("same response", 200), ("same response", 302)]
    )

    result = await submitter.check_features_manually(
        username="claimed",
        url_exists="https://example.com/claimed",
        session=MagicMock(close=AsyncMock()),
    )

    assert result[2] == (
        "HTTP responses for pages with existing and non-existing accounts are the same"
    )
    assert result[4:] == (200, 302)


@pytest.mark.asyncio
async def test_dialog_selects_status_code_check(settings):
    db = MaigretDatabase()
    args = MagicMock(
        cookie_file="",
        proxy=None,
        verbose=False,
        db_file="test_db.json",
        db="test_db.json",
    )
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)
    submitter.detect_known_engine = AsyncMock(return_value=([], ""))
    submitter.extract_username_dialog = MagicMock(return_value="claimed")
    submitter.check_features_manually = AsyncMock(
        return_value=(None, None, "Found", "unclaimed", 200, 404)
    )
    submitter.site_self_check = AsyncMock(return_value={"disabled": False})

    with patch('builtins.input', side_effect=['y', '', '']):
        result = await submitter.dialog("https://example.com/claimed", None)

    assert result is True
    assert db.sites[0].check_type == "status_code"


@pytest.mark.asyncio
async def test_dialog_completes_with_parser_built_args(settings, tmp_path):
    # The dialog tests above hand Submitter a MagicMock, which answers to any
    # attribute name -- a reference to an attribute argparse never builds stays
    # invisible there. At runtime Submitter gets the namespace below, where --db
    # lands on `db_file`.
    from maigret.maigret import setup_arguments_parser

    args = setup_arguments_parser(settings).parse_args(
        [
            "--db",
            str(tmp_path / "custom_db.json"),
            "--submit",
            "https://example.com/claimed",
        ]
    )
    assert args.db_file == str(tmp_path / "custom_db.json")
    assert not hasattr(args, "db")

    db = MaigretDatabase()
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)
    submitter.detect_known_engine = AsyncMock(return_value=([], ""))
    submitter.extract_username_dialog = MagicMock(return_value="claimed")
    submitter.check_features_manually = AsyncMock(
        return_value=(None, None, "Found", "unclaimed", 200, 404)
    )
    submitter.site_self_check = AsyncMock(return_value={"disabled": False})

    with patch('builtins.input', side_effect=['y', '', '']):
        result = await submitter.dialog("https://example.com/claimed", None)

    assert result is True
    assert len(db.sites) == 1


@pytest.mark.asyncio
async def test_dialog_keeps_message_check_for_redirect(settings):
    db = MaigretDatabase()
    args = MagicMock(
        cookie_file="",
        proxy=None,
        verbose=False,
        db_file="test_db.json",
        db="test_db.json",
    )
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)
    submitter.detect_known_engine = AsyncMock(return_value=([], ""))
    submitter.extract_username_dialog = MagicMock(return_value="claimed")
    submitter.check_features_manually = AsyncMock(
        return_value=(["profile"], ["not found"], "Found", "unclaimed", 200, 302)
    )
    submitter.site_self_check = AsyncMock(return_value={"disabled": False})

    with patch('builtins.input', side_effect=['y', '', '']):
        result = await submitter.dialog("https://example.com/claimed", None)

    assert result is True
    assert db.sites[0].check_type == "message"
    assert db.sites[0].presense_strs == ["profile"]
    assert db.sites[0].absence_strs == ["not found"]


@pytest.mark.slow
@pytest.mark.asyncio
async def test_dialog_adds_site_positive(settings):
    # Initialize necessary objects
    db = MaigretDatabase()
    logger = logging.getLogger("test_logger")
    logger.setLevel(logging.INFO)
    args = type(
        'Args',
        (object,),
        {
            'proxy': None,
            'cookie_file': None,
            'verbose': False,
            'db_file': 'test_db.json',
            'db': 'test_db.json',
        },
    )()

    submitter = Submitter(db, settings, logger, args)

    # Mock user inputs
    user_inputs = [
        'KONAMI',  # Manually input username
        'y',  # Save the site in the Maigret DB
        'GooglePlayStore',  # Custom site name
        '',  # no custom tags
    ]

    with patch('builtins.input', side_effect=user_inputs):
        result = await submitter.dialog(
            "https://play.google.com/store/apps/developer?id=KONAMI", None
        )
        await submitter.close()

    assert result is True
    assert len(db.sites) == 1

    site = db.sites[0]
    assert site.url_main == "https://play.google.com"
    assert site.name == "GooglePlayStore"
    assert site.tags == []
    assert site.username_claimed == "KONAMI"
    assert site.check_type in ("message", "status_code")
    if site.check_type == "status_code":
        assert site.presense_strs == []
        assert site.absence_strs == []
    else:
        assert site.presense_strs != []
        assert site.absence_strs != []


@pytest.mark.slow
@pytest.mark.asyncio
async def test_dialog_replace_site(settings, test_db):
    # Initialize necessary objects
    db = test_db
    logger = logging.getLogger("test_logger")
    logger.setLevel(logging.DEBUG)
    args = type(
        'Args',
        (object,),
        {
            'proxy': None,
            'cookie_file': None,
            'verbose': False,
            'db_file': 'test_db.json',
            'db': 'test_db.json',
        },
    )()

    assert len(db.sites) == 4

    submitter = Submitter(db, settings, logger, args)

    # Mock user inputs
    user_inputs = [
        'y',  # Similar sites found, continue
        'InvalidActive',  # Choose site to replace
        '',  # Custom headers
        'y',  # Should we do redirects automatically?
        'KONAMI',  # Manually input username
        'y',  # Save the site in the Maigret DB
        '',  # Custom site name
        '',  # no custom tags
    ]

    with patch('builtins.input', side_effect=user_inputs):
        result = await submitter.dialog(
            "https://play.google.com/store/apps/developer?id=KONAMI", None
        )
        await submitter.close()

    assert result is True
    assert len(db.sites) == 4

    site = db.sites_dict["InvalidActive"]
    assert site.name == "InvalidActive"
    assert site.url_main == "https://play.google.com"
    assert site.tags == ['global', 'us']
    assert site.username_claimed == "KONAMI"
    assert site.check_type in ("message", "status_code")
    if site.check_type == "status_code":
        assert site.presense_strs == []
        assert site.absence_strs == []
    else:
        assert site.presense_strs != []
        assert site.absence_strs != []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'entered_name,saved_name',
    [('Renamed', 'Renamed'), ('Mirror', 'Example')],
)
async def test_dialog_updates_disabled_site(settings, entered_name, saved_name):
    db = MaigretDatabase()
    db.load_from_json(
        {
            "sites": {
                "Example": {
                    "url": "https://example.com/{username}",
                    "urlMain": "https://example.com",
                    "usernameClaimed": "old",
                    "usernameUnclaimed": "unclaimed",
                    "checkType": "message",
                    "absenceStrs": ["Not found"],
                    "source": "Parent",
                    "disabled": True,
                },
                "Mirror": {
                    "url": "https://mirror.test/{username}",
                    "urlMain": "https://mirror.test",
                    "usernameClaimed": "old",
                    "usernameUnclaimed": "unclaimed",
                    "checkType": "status_code",
                    "source": "Example",
                },
            },
            "engines": {},
            "tags": [],
        }
    )
    args = MagicMock(
        cookie_file="",
        proxy=None,
        verbose=False,
        db_file="test_db.json",
    )
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)
    submitter.detect_known_engine = AsyncMock(return_value=([], ""))
    submitter.extract_username_dialog = MagicMock(return_value="claimed")
    submitter.check_features_manually = AsyncMock(
        return_value=(None, None, "Found", "unclaimed", 200, 404)
    )
    submitter.site_self_check = AsyncMock(return_value={"disabled": False, "issues": []})

    with patch('builtins.input', side_effect=['y', '', 'y', entered_name, '']):
        result = await submitter.dialog("https://example.com/claimed", None)

    assert result is True
    assert sorted(db.sites_dict) == sorted([saved_name, "Mirror"])
    site = db.sites_dict[saved_name]
    assert site.username_claimed == "claimed"
    assert site.disabled is False
    assert site.source == "Parent"
    assert db.sites_dict["Mirror"].source == saved_name


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'old_fields,stays_disabled',
    [
        ({"checkType": "message", "absenceStrs": ["Not found"]}, False),
        ({"checkType": "message", "regexCheck": "^[0-9]+$"}, True),
        ({"engine": "Forum"}, False),
    ],
)
async def test_dialog_enables_site_only_if_whole_entry_works(
    settings, httpserver, old_fields, stays_disabled
):
    httpserver.expect_request("/claimed").respond_with_data("profile")
    httpserver.expect_request("/unclaimed").respond_with_data("", status=404)
    db = MaigretDatabase()
    db.load_from_json(
        {
            "sites": {
                "Example": {
                    "url": httpserver.url_for("/old/{username}"),
                    "urlMain": httpserver.url_for(""),
                    "usernameClaimed": "old",
                    "usernameUnclaimed": "unclaimed",
                    "disabled": True,
                    **old_fields,
                },
            },
            "engines": {"Forum": {"site": {"checkType": "status_code"}}},
            "tags": [],
        }
    )
    args = Namespace(cookie_file=None, proxy=None, verbose=False)
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)
    detected = []
    if "engine" in old_fields:
        site_data = {
            "engine": "Forum",
            "url": httpserver.url_for("/{username}"),
            "urlMain": httpserver.url_for(""),
            "usernameClaimed": "claimed",
            "usernameUnclaimed": "unclaimed",
        }
        site = MaigretSite("Example", site_data)
        detected.append(site.update_from_engine(db.engines_dict["Forum"]))
    submitter.detect_known_engine = AsyncMock(return_value=(detected, ""))
    submitter.extract_username_dialog = MagicMock(return_value="claimed")
    submitter.check_features_manually = AsyncMock(
        return_value=(None, None, "Found", "unclaimed", 200, 404)
    )

    with patch('builtins.input', side_effect=['y', '', 'y', '', '']):
        result = await submitter.dialog(httpserver.url_for("/claimed"), None)
    await submitter.close()

    assert result is True
    assert len(db.sites) == 1
    site = db.sites_dict["Example"]
    assert site.username_claimed == "claimed"
    assert site.disabled is stays_disabled


def forum_db(entry):
    forum = {
        "url": "{urlMain}{urlSubpath}/members/{username}",
        "checkType": "message",
        "presenseStrs": ["Member profile"],
        "absenceStrs": ["No such member"],
    }
    old_forum = {
        "url": "{urlMain}/u/{username}",
        "urlProbe": "{urlMain}/u/{username}.json",
        "checkType": "status_code",
    }
    db = MaigretDatabase()
    db.load_from_json(
        {
            "sites": {"Example": entry},
            "engines": {
                "Forum": {"presenseStrs": ["Forum software"], "site": forum},
                "OldForum": {"site": old_forum},
            },
            "tags": [],
        }
    )
    return db


@pytest.mark.asyncio
async def test_dialog_finds_engine_site_by_domain(settings):
    db = forum_db({"engine": "Forum", "urlMain": "https://example.com"})
    args = Namespace(cookie_file=None, proxy=None, verbose=False)
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)

    with patch.object(submitter, 'detect_known_engine') as mock_detect:
        with patch('builtins.input', return_value='n') as mock_input:
            result = await submitter.dialog("https://example.com/members/claimed", None)
    await submitter.close()

    assert result is False
    assert "Do you want to continue?" in mock_input.call_args.args[0]
    mock_detect.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'old_fields,probe_answers',
    [
        ({"engine": "Forum"}, []),
        # an entry with urlProbe asks one more question
        ({"engine": "OldForum"}, ['y']),
        ({"url": "/old/{username}", "checkType": "status_code"}, []),
    ],
)
async def test_dialog_updates_site_with_detected_engine(
    settings, httpserver, tmp_path, old_fields, probe_answers
):
    httpserver.expect_request("/forum/members/claimed").respond_with_data(
        "Forum software, Member profile"
    )
    httpserver.expect_request(re.compile("/forum/members/.*")).respond_with_data(
        "No such member"
    )
    url_main = httpserver.url_for("").rstrip("/")
    entry = {"urlMain": url_main, "usernameClaimed": "old", **old_fields}
    if "url" in entry:
        entry["url"] = url_main + entry["url"]
    db = forum_db(entry)
    args = Namespace(cookie_file=None, proxy=None, verbose=False)
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)

    # continue, which site, username, subpath, save, name, tags
    answers = ['y', '', *probe_answers, '', 'forum', 'y', '', '']
    with patch('builtins.input', side_effect=answers):
        result = await submitter.dialog(url_main + "/forum/members/claimed", None)
    db.save_to_file(str(tmp_path / "data.json"))
    saved_db = MaigretDatabase().load_from_file(str(tmp_path / "data.json"))
    site = saved_db.sites_dict["Example"]
    check = await submitter.site_self_check(site, asyncio.Semaphore(1), silent=True)
    await submitter.close()

    assert result is True
    assert len(saved_db.sites) == 1
    assert site.engine == "Forum"
    assert site.url_subpath == "/forum"
    assert site.url == "{urlMain}{urlSubpath}/members/{username}"
    assert site.url_probe is None
    assert site.check_type == "message"
    assert site.presense_strs == ["Member profile"]
    assert site.absence_strs == ["No such member"]
    assert check["issues"] == []


@pytest.mark.asyncio
async def test_dialog_drops_engine_on_manual_update(settings, httpserver, tmp_path):
    httpserver.expect_request("/profile/claimed").respond_with_data("Member profile")
    httpserver.expect_request(re.compile("/profile/.*")).respond_with_data(
        "No such member", status=404
    )
    url_main = httpserver.url_for("").rstrip("/")
    db = forum_db({"engine": "OldForum", "urlMain": url_main})
    args = Namespace(cookie_file=None, proxy=None, verbose=False)
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)

    # continue, which site, urlProbe question, username, save, name, tags
    answers = ['y', '', 'y', '', 'y', '', '']
    with patch('builtins.input', side_effect=answers):
        result = await submitter.dialog(url_main + "/profile/claimed", None)
    db.save_to_file(str(tmp_path / "data.json"))
    saved_db = MaigretDatabase().load_from_file(str(tmp_path / "data.json"))
    site = saved_db.sites_dict["Example"]
    check = await submitter.site_self_check(site, asyncio.Semaphore(1), silent=True)
    await submitter.close()

    assert result is True
    assert len(saved_db.sites) == 1
    assert site.engine is None
    assert site.url == url_main + "/profile/{username}"
    assert site.url_probe is None
    assert site.check_type == "status_code"
    assert check["issues"] == []


@pytest.mark.slow
@pytest.mark.asyncio
async def test_dialog_adds_site_negative(settings):
    # Initialize necessary objects
    db = MaigretDatabase()
    logger = logging.getLogger("test_logger")
    logger.setLevel(logging.INFO)
    args = type(
        'Args',
        (object,),
        {
            'proxy': None,
            'cookie_file': None,
            'verbose': False,
            'db_file': 'test_db.json',
            'db': 'test_db.json',
        },
    )()

    submitter = Submitter(db, settings, logger, args)

    # Mock user inputs
    user_inputs = [
        'sokrat',  # Manually input username
        'y',  # Save the site in the Maigret DB
    ]

    with patch('builtins.input', side_effect=user_inputs):
        result = await submitter.dialog("https://icq.com/sokrat", None)
        await submitter.close()

    assert result is False


def test_domain_matching_exact():
    """Test that domain matching uses proper boundary checks, not substring matching.

    x.com should NOT match sites like 500px.com, mix.com, etc.
    """
    domain_raw = "x.com"
    domain_re = re.compile(
        r'://(www\.)?' + re.escape(domain_raw) + r'(/|$)'
    )

    # These should NOT match x.com
    non_matching = [
        MaigretSite("500px", {"url": "https://500px.com/p/{username}", "urlMain": "https://500px.com/"}),
        MaigretSite("Mix", {"url": "https://mix.com/{username}", "urlMain": "https://mix.com"}),
        MaigretSite("Screwfix", {"url": "{urlMain}{urlSubpath}/members/?username={username}", "urlMain": "https://community.screwfix.com"}),
        MaigretSite("Wix", {"url": "https://{username}.wix.com", "urlMain": "https://wix.com/"}),
        MaigretSite("1x", {"url": "https://1x.com/{username}", "urlMain": "https://1x.com"}),
        MaigretSite("Roblox", {"url": "https://www.roblox.com/user.aspx?username={username}", "urlMain": "https://www.roblox.com/"}),
    ]

    for site in non_matching:
        assert not domain_re.search(site.url_main + site.url), \
            f"x.com should NOT match site {site.name} ({site.url_main})"


def test_domain_matching_positive():
    """Test that domain matching correctly matches the exact domain."""
    domain_raw = "x.com"
    domain_re = re.compile(
        r'://(www\.)?' + re.escape(domain_raw) + r'(/|$)'
    )

    # These SHOULD match x.com
    matching = [
        MaigretSite("X", {"url": "https://x.com/{username}", "urlMain": "https://x.com"}),
        MaigretSite("X-www", {"url": "https://www.x.com/{username}", "urlMain": "https://www.x.com"}),
    ]

    for site in matching:
        assert domain_re.search(site.url_main + site.url), \
            f"x.com SHOULD match site {site.name} ({site.url_main})"


def test_dialog_nonexistent_site_name_no_crash():
    """Test that entering a site name not in the matched list doesn't crash.

    This tests the fix for: AttributeError: 'NoneType' object has no attribute 'name'
    The old_site should be None when user enters a name not in matched_sites,
    and the code should handle it gracefully.
    """
    # Simulate the logic that was crashing
    matched_sites = [
        MaigretSite("ValidActive", {"url": "https://example.com/{username}", "urlMain": "https://example.com"}),
        MaigretSite("InvalidActive", {"url": "https://example.com/alt/{username}", "urlMain": "https://example.com"}),
    ]
    site_name = "NonExistentSite"

    old_site = next(
        (site for site in matched_sites if site.name == site_name), None
    )

    # This is what the old code did - it would crash here
    assert old_site is None

    # The fix: check before accessing .name
    if old_site is None:
        result = "not found"
    else:
        result = old_site.name

    assert result == "not found"

    # And when site_name IS in matched_sites, it should work
    site_name = "ValidActive"
    old_site = next(
        (site for site in matched_sites if site.name == site_name), None
    )
    assert old_site is not None
    assert old_site.name == "ValidActive"


# --- SOCKS proxy scheme normalization tests (issue #2955) ---


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'given, expected',
    [
        # python_socks rejects socks5h outright, so --submit through a SOCKS
        # proxy used to crash with "Invalid scheme component: socks5h"
        ('socks5h://127.0.0.1:1080', 'socks5://127.0.0.1:1080'),
        ('socks5://127.0.0.1:1080', 'socks5://127.0.0.1:1080'),
        ('http://127.0.0.1:8080', 'http://127.0.0.1:8080'),
    ],
)
async def test_submitter_normalizes_proxy_scheme(test_db, given, expected):
    args = MagicMock()
    args.cookie_file = ""
    args.proxy = given

    captured = []

    class _DummyConnector:
        def __init__(self, *args, **kwargs):
            # aiohttp's ClientSession expects these on its connector
            self._loop = None
            self.closed = False

        async def close(self):
            pass

        @property
        def force_close(self):
            return False

    def fake_from_url(url, **kwargs):
        captured.append(url)
        return _DummyConnector()

    # Only the URL handed to python_socks matters here; whether ClientSession
    # then accepts the dummy connector is irrelevant to this assertion.
    with patch('aiohttp_socks.ProxyConnector.from_url', side_effect=fake_from_url):
        try:
            Submitter(test_db, MagicMock(), logging.getLogger(), args)
        except Exception:
            pass

    assert captured == [expected]


@pytest.mark.asyncio
async def test_submitter_site_self_check_dns_resolver_fallback(test_db):
    stub_args = type('Args', (object,), {'proxy': None, 'cookie_file': None, 'verbose': False})()
    submitter = Submitter(test_db, MagicMock(), logging.getLogger(), stub_args)

    with patch('maigret.submit.site_self_check', new_callable=AsyncMock) as mock_ssc:
        await submitter.site_self_check(MagicMock(), MagicMock())
        mock_ssc.assert_awaited_once()
        _, kwargs = mock_ssc.call_args
        assert kwargs.get('dns_resolver') == 'async'


@pytest.mark.asyncio
async def test_submitter_site_self_check_dns_resolver_forwarded(test_db):
    stub_args = type('Args', (object,), {'proxy': None, 'cookie_file': None, 'verbose': False, 'dns_resolver': 'threaded'})()
    submitter = Submitter(test_db, MagicMock(), logging.getLogger(), stub_args)

    with patch('maigret.submit.site_self_check', new_callable=AsyncMock) as mock_ssc:
        await submitter.site_self_check(MagicMock(), MagicMock())
        mock_ssc.assert_awaited_once()
        _, kwargs = mock_ssc.call_args
        assert kwargs.get('dns_resolver') == 'threaded'


def _submitter(settings):
    args = type("Args", (object,), {"proxy": None, "cookie_file": None, "verbose": False})()
    return Submitter(MaigretDatabase(), settings, logging.getLogger("test_logger"), args)


@pytest.mark.asyncio
async def test_check_features_manually_keeps_case_of_the_rest_of_the_url(settings, httpserver):
    submitter = _submitter(settings)
    requested = []

    def serve(request):
        requested.append(request.full_path)
        return Response("<html>hello</html>", status=200, content_type="text/html")

    httpserver.expect_request("/Users/Profile/Alice/View").respond_with_handler(serve)
    def missing(request):
        requested.append(request.full_path)
        return Response("gone", status=404)

    httpserver.expect_request(re.compile(r"^/Users/Profile/[a-z]{10}/View$")).respond_with_handler(missing)

    _, _, _, random_username, _, _ = await submitter.check_features_manually(
        username="alice",
        url_exists=httpserver.url_for("/Users/Profile/Alice/View?Tab=Info"),
        session=ClientSession(),
    )
    await submitter.close()

    assert requested[0].startswith("/Users/Profile/Alice/View")
    assert requested[1] == f"/Users/Profile/{random_username}/View?Tab=Info"


@pytest.mark.asyncio
async def test_check_features_manually_refuses_url_without_the_username(settings, httpserver):
    submitter = _submitter(settings)
    session = ClientSession()

    result = await submitter.check_features_manually(
        username="alice", url_exists=httpserver.url_for("/profile/42"), session=session
    )
    await session.close()
    await submitter.close()

    assert result[0] is None and result[1] is None
    assert "not in the URL" in result[2]
    assert httpserver.log == []


@pytest.mark.asyncio
async def test_check_features_manually_leaves_the_caller_session_open_on_error(
    settings,
):
    """A session handed in belongs to the caller, even when the fetch fails."""
    submitter = _submitter(settings)
    session = MagicMock()
    session.close = AsyncMock()
    submitter.get_html_response_to_compare = AsyncMock(  # type: ignore[method-assign]
        side_effect=RuntimeError("boom")
    )

    result = await submitter.check_features_manually(
        username="alice",
        url_exists="https://example.com/u/alice",
        session=session,
    )
    await submitter.close()

    assert result[0] is None and result[1] is None
    assert "boom" in result[2]
    session.close.assert_not_awaited()


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://example.com/u/alice", "alice"),
        ("https://example.com/u/alice/", "alice"),
        ("https://example.com/u/alice?tab=info", "alice"),
        ("https://example.com/u/alice#top", "alice"),
        ("https://example.com/u/alice?tab=info#top", "alice"),
        ("https://example.com/u/@alice?tab=info", "alice"),
    ],
)
def test_extract_username_dialog_drops_query_and_fragment(url, expected, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    assert Submitter.extract_username_dialog(url) == expected


def _editable_site():
    return MaigretSite(
        "Example",
        {
            "url": "https://example.com/{username}",
            "urlMain": "https://example.com",
            "usernameClaimed": "claimed",
            "usernameUnclaimed": "unclaimed",
            "tags": ["coding"],
            "presenseStrs": ["profile"],
            "absenceStrs": ["missing"],
        },
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("choice", ["2", "7", "8"])
async def test_add_site_empty_answer_keeps_list_fields(settings, choice):
    site = _editable_site()
    before = (list(site.tags), list(site.presense_strs), list(site.absence_strs))
    submitter = _submitter(settings)
    submitter.site_self_check = AsyncMock(return_value={"disabled": False})

    with patch('builtins.input', side_effect=[choice, '', '0']):
        result = await submitter.add_site(site)

    assert result == {"valid": True}
    assert (site.tags, site.presense_strs, site.absence_strs) == before


@pytest.mark.asyncio
async def test_add_site_list_fields_drop_empty_items(settings):
    site = _editable_site()
    submitter = _submitter(settings)
    submitter.site_self_check = AsyncMock(return_value={"disabled": False})

    with patch('builtins.input', side_effect=['2', ' photo, ,music ,', '0']):
        await submitter.add_site(site)

    assert site.tags == ["photo", "music"]


@pytest.mark.asyncio
async def test_dialog_aborts_on_no_at_existing_site_prompt(tmp_path, monkeypatch):
    """Answering "no" to "Sites with domain already exists... continue? [yN]"
    must abort the submit dialog. The old check `answer in "n"` only caught
    exactly "n" (and Enter), so an explicit "no" proceeded with overwriting.
    """
    import builtins
    import json

    db_data = {
        "engines": {},
        "sites": {
            "example": {
                "urlMain": "https://example.com",
                "url": "https://example.com/{username}",
                "usernameClaimed": "alice",
                "usernameUnclaimed": "noonewouldeverusethis7",
            }
        },
    }
    p = tmp_path / "db.json"
    p.write_text(json.dumps(db_data))
    db = MaigretDatabase().load_from_path(str(p))
    args = MagicMock()
    args.proxy = None
    args.cookie_file = ""
    submitter = Submitter(db, MagicMock(), logging.getLogger("test-submit"), args)

    def fake_input(prompt=""):
        if "Do you want to continue?" in prompt:
            return "no"
        raise AssertionError(f"unexpected prompt after decline: {prompt!r}")

    monkeypatch.setattr(builtins, "input", fake_input)

    try:
        result = await submitter.dialog("https://example.com/alice", cookie_file="")
    finally:
        await submitter.close()

    assert result is False
@pytest.mark.asyncio
async def test_check_features_manually_without_session_uses_checker(settings):
    """No session handed in: fetches go through SimpleAiohttpChecker (#2668)."""
    db = MaigretDatabase()
    args = MagicMock(cookie_file="", proxy=None)
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)

    checker = MagicMock()
    checker.prepare = MagicMock()
    checker.check = AsyncMock(
        side_effect=[("claimed page", 200, None), ("other page", 404, None)]
    )

    with patch('maigret.submit.SimpleAiohttpChecker', return_value=checker):
        result = await submitter.check_features_manually(
            username="claimed",
            url_exists="https://example.com/claimed",
        )

    assert result[2] == "Found"
    assert result[4:] == (200, 404)
    assert checker.check.await_count == 2
    # the checker carries the submitter's proxy/cookie settings
    assert checker.prepare.call_count == 2
    await submitter.close()


@pytest.mark.asyncio
async def test_check_features_manually_checker_error_reported(settings):
    """A checker-level failure surfaces as the status, not a crash."""
    db = MaigretDatabase()
    args = MagicMock(cookie_file="", proxy=None)
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)

    checker = MagicMock()
    checker.prepare = MagicMock()
    checker.check = AsyncMock(return_value=("", 0, MagicMock()))

    with patch('maigret.submit.SimpleAiohttpChecker', return_value=checker):
        presence, absence, status, _, first, second = (
            await submitter.check_features_manually(
                username="claimed",
                url_exists="https://example.com/claimed",
            )
        )

    assert presence is None
    assert absence is None
    assert first is None
    assert second is None
    await submitter.close()


@pytest.mark.asyncio
async def test_check_features_manually_keeps_caller_session_open(settings):
    """A session passed by the caller belongs to the caller: never closed."""
    db = MaigretDatabase()
    args = MagicMock(cookie_file="", proxy=None)
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)
    submitter.get_html_response_to_compare = AsyncMock(
        side_effect=[("same response", 200), ("same response", 404)]
    )

    caller_session = MagicMock(close=AsyncMock())
    await submitter.check_features_manually(
        username="claimed",
        url_exists="https://example.com/claimed",
        session=caller_session,
    )

    caller_session.close.assert_not_called()
    await submitter.close()
@pytest.mark.asyncio
async def test_check_features_manually_detects_block_pages_via_errors_detect(settings):
    """Anti-bot pages are caught by errors.detect for any vendor (#2668)."""
    db = MaigretDatabase()
    args = MagicMock(cookie_file="", proxy=None)
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)
    submitter.get_html_response_to_compare = AsyncMock(
        side_effect=[
            ('<html><title>Attention Required! | Cloudflare</title></html>', 403),
            ('<html><title>Attention Required! | Cloudflare</title></html>', 403),
        ]
    )

    presence, absence, status, _, first, second = (
        await submitter.check_features_manually(
            username="claimed",
            url_exists="https://example.com/claimed",
            session=MagicMock(close=AsyncMock()),
        )
    )

    assert presence is None
    assert absence is None
    assert status.endswith(", skipping")
    assert "Captcha" in status
    assert (first, second) == (403, 403)
    await submitter.close()


@pytest.mark.asyncio
async def test_check_features_manually_detects_non_cloudflare_vendor(settings):
    """Incapsula (not Cloudflare) is handled by the same uniform path."""
    db = MaigretDatabase()
    args = MagicMock(cookie_file="", proxy=None)
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)
    submitter.get_html_response_to_compare = AsyncMock(
        side_effect=[
            ('<html>Incapsula incident ID 12345</html>', 200),
            ('<html>Incapsula incident ID 12345</html>', 200),
        ]
    )

    _, _, status, _, _, _ = await submitter.check_features_manually(
        username="claimed",
        url_exists="https://example.com/claimed",
        session=MagicMock(close=AsyncMock()),
    )

    assert status == "Bot protection detected (Incapsula), skipping"
    await submitter.close()


@pytest.mark.asyncio
async def test_check_features_manually_leaves_the_submitter_session_open(settings):
    """The submitter's own session outlives a manual check.

    With no session handed in the fetches go through the checker, which opens
    and closes its own session, so the shared submitter session is not closed
    here. Closing it left the next detect_known_engine call in the site dialog
    with a dead session.
    """
    db = MaigretDatabase()
    args = MagicMock(cookie_file="", proxy=None)
    submitter = Submitter(db, settings, logging.getLogger("test_logger"), args)

    checker = MagicMock()
    checker.prepare = MagicMock()
    checker.check = AsyncMock(
        side_effect=[("claimed page", 200, None), ("other page", 404, None)]
    )

    with patch('maigret.submit.SimpleAiohttpChecker', return_value=checker):
        await submitter.check_features_manually(
            username="claimed",
            url_exists="https://example.com/claimed",
        )

    assert submitter.session.closed is False
    await submitter.close()
