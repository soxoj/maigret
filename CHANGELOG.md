# Changelog

## [0.6.8] - 2026-12-31

### Highlights

- **Over 31,000 live sites**, up from 10,335 in 0.6.7.
- **Eight new engines**: MyBB, Discuz!, PeerTube, Misskey, DLE, Chevereto, Invision Community and SMF.
- **False positives on random usernames: 0.17%**, measured on 25 December. Checks now look for something only a real profile has, dead and login-only sites are disabled, and parked domains, bot challenges and login pages no longer count as found accounts. Not comparable with the 0.6.7 figure: the database tripled and the count is stricter.
- **New `--confidence`** labels a found account by how much the check actually proves.
- **PDF reports are now an optional install**: `pip install 'maigret[pdf]'`. A plain install is eleven packages lighter.
- **Every request a scan sends now goes through `--proxy`**, and scans started from the web interface follow the proxy flags too.
- **The web interface can ask for a password: set `MAIGRET_WEB_PASSWORD`.** It's off by default.
- **A search that checked nothing now exits with code 2** instead of 0.
- **Ctrl+C keeps the reports** for everything checked so far.

### Notes

- curl-cffi is held at `>=0.16,<0.17.1`: with 0.17.1, sites checked with a TLS fingerprint get challenged more often. Distributions should keep 0.17.0 for now.
- 500px, LeetCode, Anilist, Hey and Ybox are checked again in 0.6.7 and older, which download the same site database.
- Usernames with a `/` are no longer checked on sites where accounts are subdomains.
- Maigret no longer reads `~/.netrc`. If you keep your `HTTP_PROXY` password there, put it in the proxy URL instead.
- A `settings.json` in the current folder can no longer change `db_update_meta_url` or `openai_api_base_url`. Set them in `~/.maigret/settings.json`.
- Invalid option values, including unknown `--site` and `--tags`, a malformed proxy or a bad gateway address in `settings.json`, now stop the run at startup.
- `--xmind`, `--graph` and PDF reports now fail before the search when their optional package is missing.
- Reports escape untrusted text, show lists as lists, and survive long and unusual usernames (#3613, thanks @hakarrr).
- `--submit` finishes its dialog again and finds engine-based sites by domain.
- Web UI: saved site names in the settings modal are now rendered as text (#3768)
- Cookies imported from a file keep their Secure and host-only flags (#3769, thanks @hakarrr)
- PDF reports: svglib bumped to 2.5.0 and pypdf to 7.2.0 (#3856, #3857)
- networkx 3 is now allowed (`>=2.6.3,<4`), but CI tests only 2.8.8.
- The sdist now ships the test suite.

## What's Changed
* Bump to 0.6.7 by @soxoj in https://github.com/soxoj/maigret/pull/3479
* Document the site count checklist and what the release artifacts are built from by @soxoj in https://github.com/soxoj/maigret/pull/3480
* Require results list marker on Dota2 search checks by @DevCop95 in https://github.com/soxoj/maigret/pull/3486
* Fix mau false positives with a profile marker and cp1251 decoding by @niukanen1 in https://github.com/soxoj/maigret/pull/3474
* fix: detect Imunify360 WebShield and Stile HTTP 200 bot-protection challenges by @DevCop95 in https://github.com/soxoj/maigret/pull/3459
* Add popular Dutch sites, fix Tweakers false positive, disable dead NL entries by @7677865466 in https://github.com/soxoj/maigret/pull/3485
* Upgrade soupsieve to ^4.0 on Python >=3.11.5 by @DevCop95 in https://github.com/soxoj/maigret/pull/3487
* build(deps): bump svglib from 2.2.0 to 2.3.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3472
* Rewrite "Used by" as "Trusted by" with usage numbers, and host the asciicast previews in the repo by @soxoj in https://github.com/soxoj/maigret/pull/3492
* Allow {username} in presence/absence markers; add Invision Community engine by @7677865466 in https://github.com/soxoj/maigret/pull/3491
* Sign Windows release builds through SignPath by @soxoj in https://github.com/soxoj/maigret/pull/3497
* Add SMF (Simple Machines Forum) engine and seven Dutch SMF forums by @7677865466 in https://github.com/soxoj/maigret/pull/3489
* Dutch strings for the vBulletin and phpBB engines by @7677865466 in https://github.com/soxoj/maigret/pull/3490
* Add 14 Dutch phpBB and Flarum forums by @7677865466 in https://github.com/soxoj/maigret/pull/3484
* [LAPOINTE] Add 68 sites by @soxoj in https://github.com/soxoj/maigret/pull/3482
* Keep manual Windows builds out of the push concurrency group by @soxoj in https://github.com/soxoj/maigret/pull/3499
* Keep the sites database out of newline conversion so its hash survives a checkout by @soxoj in https://github.com/soxoj/maigret/pull/3496
* [LAPOINTE] Add 12 sites by @soxoj in https://github.com/soxoj/maigret/pull/3501
* [LAPOINTE] Add 440 sites by @soxoj in https://github.com/soxoj/maigret/pull/3495
* Harden `/settings` redirect to prevent open redirect via referrer by @soxoj with @Copilot in https://github.com/soxoj/maigret/pull/3016
* Disable unreliable Polymarket check by @Sushanth012 in https://github.com/soxoj/maigret/pull/3072
* Label the nightly Windows build with its build date and point at the stable asset by @soxoj in https://github.com/soxoj/maigret/pull/3481
* Add 4 Dutch XenForo forums and Dutch strings for the XenForo engine by @soxoj in https://github.com/soxoj/maigret/pull/3504
* Disable the Interfaith check behind its XenForo bot guard by @niukanen1 in https://github.com/soxoj/maigret/pull/3503
* build(deps): bump socid-extractor from 0.1.1 to 0.1.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3494
* build(deps): bump certifi from 2026.10.23 to 2026.11.20 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3493
* fix: ignore non-object activation cache roots by @hakarrr in https://github.com/soxoj/maigret/pull/3429
* fix: finish verified database writes before replacing cache by @hakarrr in https://github.com/soxoj/maigret/pull/3431
* fix: tolerate unusable updater state during startup by @hakarrr in https://github.com/soxoj/maigret/pull/3433
* fix: reject worker counts that silently skip all checks by @hakarrr in https://github.com/soxoj/maigret/pull/3435
* fix: preserve previous XMind report when regeneration fails by @hakarrr in https://github.com/soxoj/maigret/pull/3439
* fix: reject non-object settings JSON with a clear startup error by @hakarrr in https://github.com/soxoj/maigret/pull/3441
* fix: keep web results usable without the optional PDF backend by @hakarrr in https://github.com/soxoj/maigret/pull/3445
* fix: keep live scans controllable after stream disconnects by @hakarrr in https://github.com/soxoj/maigret/pull/3446
* fix: forward cookie files to TLS-impersonated profile checks by @hakarrr in https://github.com/soxoj/maigret/pull/3448
* fix: preserve confirmed profiles when optional enrichment times out by @hakarrr in https://github.com/soxoj/maigret/pull/3447
* fix: preserve extracted list associations in graph reports by @hakarrr in https://github.com/soxoj/maigret/pull/3453
* fix: isolate classic web searches started in the same second by @hakarrr in https://github.com/soxoj/maigret/pull/3454
* fix: preserve distinct identifier types throughout CLI traversal by @hakarrr in https://github.com/soxoj/maigret/pull/3449
* fix: keep domain resolver failures unknown and retryable by @hakarrr in https://github.com/soxoj/maigret/pull/3456
* build(deps): bump xhtml2pdf from 0.2.28 to 0.2.29 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3510
* build(deps): bump python-dateutil from 2.9.0.post0 to 3.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3509
* Disable eight sites that went behind a login or away, fix three checks by @soxoj in https://github.com/soxoj/maigret/pull/3512
* [LAPOINTE] Add 36 sites by @soxoj in https://github.com/soxoj/maigret/pull/3511
* Add 539 sites (Dutch communities, forums on supported engines) by @7677865466 in https://github.com/soxoj/maigret/pull/3505
* Add 1,120 forums running supported engines by @7677865466 in https://github.com/soxoj/maigret/pull/3506
* fix: reject negative retry budgets before starting checks by @hakarrr in https://github.com/soxoj/maigret/pull/3437
* fix: preserve web reports for colliding sanitized usernames by @hakarrr in https://github.com/soxoj/maigret/pull/3455
* fix: preserve AI analysis across SSE event boundaries by @hakarrr in https://github.com/soxoj/maigret/pull/3451
* Escape braces in the report folder before formatting report file names (issue #3415) by @goranai in https://github.com/soxoj/maigret/pull/3416
* fix(cli): report an unreadable --cookies-jar-file instead of a traceback by @qianeric-backup in https://github.com/soxoj/maigret/pull/3507
* fix(cli): report a malformed or unreachable --parse URL instead of a traceback by @qianeric-backup in https://github.com/soxoj/maigret/pull/3508
* Fix Discord false positives: require taken:true marker and tighten regexCheck (#3165) by @DevCop95 in https://github.com/soxoj/maigret/pull/3513
* Add 7 sites popular in NL (ModLand, WallpaperCave, SerienStream, Aryion, AniMedia, PokeFarm, GTA5-Mods) by @7677865466 in https://github.com/soxoj/maigret/pull/3518
* Require profile title marker on Diveforum checks (#3289) by @DevCop95 in https://github.com/soxoj/maigret/pull/3514
* LiveLib: profile marker check over the Chrome client by @niukanen1 in https://github.com/soxoj/maigret/pull/3515
* Disable Itfy and point webflow.com at profile pages by @soxoj in https://github.com/soxoj/maigret/pull/3533
* Re-enable four sites with a username that still exists by @soxoj in https://github.com/soxoj/maigret/pull/3534
* Move three forums from vBulletin to XenForo and re-enable them by @soxoj in https://github.com/soxoj/maigret/pull/3535
* Treat the phpBB search flood page as unknown, not as not found by @soxoj in https://github.com/soxoj/maigret/pull/3536
* Disable two sites that answer every profile with a login page by @soxoj in https://github.com/soxoj/maigret/pull/3537
* Disable six sites that claim every username, treat qna.center's hosting check as unknown by @soxoj in https://github.com/soxoj/maigret/pull/3538
* Mark GreasyFork, ForumKinopoisk and OP.GG as similar-name searches by @soxoj in https://github.com/soxoj/maigret/pull/3539
* Show how to run maigret from a script or an AI agent in --help and on argument errors by @soxoj in https://github.com/soxoj/maigret/pull/3540
* Print a short message instead of a traceback when maigret crashes by @soxoj in https://github.com/soxoj/maigret/pull/3541
* Add 1,158 sites running supported engines or plain profile URLs by @7677865466 in https://github.com/soxoj/maigret/pull/3516
* Add MyBB and Discuz! engines with 680 forums by @7677865466 in https://github.com/soxoj/maigret/pull/3520
* Add PeerTube, Misskey, DLE and Chevereto engines with 1,055 sites by @7677865466 in https://github.com/soxoj/maigret/pull/3521
* Add 405 Forgejo/Gogs/Gitea and Pleroma/Akkoma/GoToSocial instances by @7677865466 in https://github.com/soxoj/maigret/pull/3522
* Update sponsorship section in README by @soxoj in https://github.com/soxoj/maigret/pull/3559
* Disable two new sites that answer every profile with a login page by @soxoj in https://github.com/soxoj/maigret/pull/3560
* Send qna.center the cookie its hosting check expects by @soxoj in https://github.com/soxoj/maigret/pull/3561
* Give Docker Hub its own short README about running the images by @soxoj in https://github.com/soxoj/maigret/pull/3563
* Fill in missing site ranks from Majestic Million by @soxoj in https://github.com/soxoj/maigret/pull/3568
* Require a CSRF token on web UI POST routes by @hakarrr in https://github.com/soxoj/maigret/pull/3556
* Keep the query and fragment out of a username detected from a profile… by @hakarrr in https://github.com/soxoj/maigret/pull/3530
* Fall back to UTF-8 when the response charset is unknown by @hakarrr in https://github.com/soxoj/maigret/pull/3566
* Fix or disable nine sites that would sit in the default top 500 without giving results by @soxoj in https://github.com/soxoj/maigret/pull/3569
* fix(submit): repair never-matching numeric token pattern by @hakarrr in https://github.com/soxoj/maigret/pull/3574
* fix(submit): accept "yes" at the save-site prompt by @hakarrr in https://github.com/soxoj/maigret/pull/3575
* fix(submit): pass the mainpage URL to engine detection, not the profi… by @hakarrr in https://github.com/soxoj/maigret/pull/3576
* Escape untrusted values in the Markdown report by @hakarrr in https://github.com/soxoj/maigret/pull/3531
* Detect the country from country_code and locale values in the report by @hakarrr in https://github.com/soxoj/maigret/pull/3582
* Let the diagnostic scripts read sites with big headers and bad charsets by @hakarrr in https://github.com/soxoj/maigret/pull/3581
* Show a failed web search as failed, and search each username once by @hakarrr in https://github.com/soxoj/maigret/pull/3584
* Stop a malformed links field from losing a found account by @hakarrr in https://github.com/soxoj/maigret/pull/3585
* Detect usernames in links for sites with a prefix-style regexCheck by @hakarrr in https://github.com/soxoj/maigret/pull/3586
* Disable the pixelexit.com check, its member profiles are gone (#3571) by @hakarrr in https://github.com/soxoj/maigret/pull/3579
* Fix the genglobal.org check, its 202 challenge pages read as claimed (#3572) by @hakarrr in https://github.com/soxoj/maigret/pull/3580
* build(deps): bump lxml from 6.1.3 to 6.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3592
* Reject a negative `--top-sites` value instead of widening the scan by @qianeric-backup in https://github.com/soxoj/maigret/pull/3587
* Fix false unknown id type warning for empty values by @adityajai119 in https://github.com/soxoj/maigret/pull/3578
* Fix the Ani World check, profiles moved from /user/profil/ to /user/ (#3594) by @hakarrr in https://github.com/soxoj/maigret/pull/3596
* Move 25 enabled sites from http:// to https:// profile URLs by @juliosuas in https://github.com/soxoj/maigret/pull/3590
* Add Modrinth, Wokwi and Exercism by @hakarrr in https://github.com/soxoj/maigret/pull/3605
* Add SpaceHey and the HackTheBox forum by @hakarrr in https://github.com/soxoj/maigret/pull/3608
* Add 11 sites: Aparat, Artbreeder, Chocolatey, Coda, Neocities, Zenn, Game Jolt, Pillowfort, stats.fm, YesWeHack, eToro by @hakarrr in https://github.com/soxoj/maigret/pull/3617
* Add Habbo regional hotels (com, de, es, fi, fr, it) and Origins (com, es) by @hakarrr in https://github.com/soxoj/maigret/pull/3618
* Add 8 Mastodon instances by @hakarrr in https://github.com/soxoj/maigret/pull/3619
* Add 13 sites: Bimpos, Bio Site, Cafecito, DIBIZ, Donatello, Habtium, hoo.be, Pokec, Pravda.me, solo.to, Warmerise, Topwar, Planoly by @hakarrr in https://github.com/soxoj/maigret/pull/3620
* Add 6 sites: Brickset, Blogmarks, dot.cards, Poe, ruVoIP.net, Actors Access by @hakarrr in https://github.com/soxoj/maigret/pull/3621
* Add 11 sites: Lemon8, Vibilagare, DateInAsia, UEFConnect, Uwumarket, Commudle, Donatty, Komi, TipeeeStream, StreamElements, Zepeto by @hakarrr in https://github.com/soxoj/maigret/pull/3630
* Reject nan and inf for --timeout by @hakarrr in https://github.com/soxoj/maigret/pull/3609
* Abort the submit dialog when the user answers "no" by @hakarrr in https://github.com/soxoj/maigret/pull/3627
* Don't crash on long or unusual usernames when writing report files by @hakarrr in https://github.com/soxoj/maigret/pull/3613
* Write the site database atomically in save_to_file by @hakarrr in https://github.com/soxoj/maigret/pull/3614
* Reject --permute with more than 6 usernames by @hakarrr in https://github.com/soxoj/maigret/pull/3616
* Name the program maigret in the usage line by @hakarrr in https://github.com/soxoj/maigret/pull/3643
* build(deps): bump lxml from 6.2.0 to 6.2.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3653
* Compare timezone-aware and naive dates when picking first seen by @hakarrr in https://github.com/soxoj/maigret/pull/3623
* Ignore a web settings file that is not a JSON object by @hakarrr in https://github.com/soxoj/maigret/pull/3625
* Allow networkx 3 and use the SPDX license id by @hakarrr in https://github.com/soxoj/maigret/pull/3639
* Fix Giphy false negatives by using status_code check by @hakarrr in https://github.com/soxoj/maigret/pull/3669
* Keep the previous PDF report when rendering fails by @hakarrr in https://github.com/soxoj/maigret/pull/3624
* Reject a zero or negative timeout and site count in the web settings by @hakarrr in https://github.com/soxoj/maigret/pull/3626
* Ship the test suite and the files it reads in the sdist by @hakarrr in https://github.com/soxoj/maigret/pull/3642
* Disable Periscope and pikabu.monster, both dead by @hakarrr in https://github.com/soxoj/maigret/pull/3670
* Disable the Sugoidesu check, Cloudflare challenges every request (#3519) by @hakarrr in https://github.com/soxoj/maigret/pull/3671
* Fix Esate check and disable three broken sites by @juliosuas in https://github.com/soxoj/maigret/pull/3657
* Fix the Metacritic check, its profile marker is gone by @Franco944796 in https://github.com/soxoj/maigret/pull/3665
* Fix four checks whose not-found markers went stale by @Franco944796 in https://github.com/soxoj/maigret/pull/3666
* Treat TikTok's statusCode 10221 page as not found by @hakarrr in https://github.com/soxoj/maigret/pull/3668
* Fix the chaos.social check, the instance rejects Maigret's default headers by @Franco944796 in https://github.com/soxoj/maigret/pull/3672
* Fix the Anilist check, use the GraphQL API by @Franco944796 in https://github.com/soxoj/maigret/pull/3673
* Move 8 enabled sites from http:// to https:// profile URLs by @juliosuas in https://github.com/soxoj/maigret/pull/3678
* Move 8 forum urlMain values from http:// to https:// by @juliosuas in https://github.com/soxoj/maigret/pull/3679
* Tighten the permissions of an existing activation cache file by @hakarrr in https://github.com/soxoj/maigret/pull/3612
* Clean up site database: remove six duplicate entries, fix probe usernames the regexCheck rejects by @hakarrr in https://github.com/soxoj/maigret/pull/3675
* Disable 103 sites whose domain no longer exists (NXDOMAIN) by @hakarrr in https://github.com/soxoj/maigret/pull/3646
* masto.es: detect the account marker in the lookup API response by @niukanen1 in https://github.com/soxoj/maigret/pull/3684
* Require canonical designer marker in the Vsemayki check (#3266) by @fanjiahe in https://github.com/soxoj/maigret/pull/3685
* Require a profile marker in the Proshkolu check (#3532) by @hakarrr in https://github.com/soxoj/maigret/pull/3664
* Require room dossier marker on ChaturBate checks (#3267) by @DevCop95 in https://github.com/soxoj/maigret/pull/3629
* Update sponsorship section in README by @soxoj in https://github.com/soxoj/maigret/pull/3681
* Guard five more country zones that are spelling, not geography by @soxoj in https://github.com/soxoj/maigret/pull/3718
* Tag 69 Latin American and Moroccan sites by country by @soxoj in https://github.com/soxoj/maigret/pull/3717
* Disable the compcar.ru check: member pages answer 410 Gone by @niukanen1 in https://github.com/soxoj/maigret/pull/3715
* Disable wavedream.wiki, its hosting account is suspended by @hakarrr in https://github.com/soxoj/maigret/pull/3645
* Disable the kanzenshuu.com/forum check, its profiles need a login (#3682) by @Franco944796 in https://github.com/soxoj/maigret/pull/3690
* Disable two sites that answer every profile with a login page by @Franco944796 in https://github.com/soxoj/maigret/pull/3691
* Disable 3 sites that no longer serve profiles by @Franco944796 in https://github.com/soxoj/maigret/pull/3692
* Disable Tripster: profiles are no longer addressable by username by @NovaCode37 in https://github.com/soxoj/maigret/pull/3256
* Fix the Xing check, the og:type meta tag changed attribute order by @Franco944796 in https://github.com/soxoj/maigret/pull/3687
* Update the test account of two sites whose recorded one is gone by @Franco944796 in https://github.com/soxoj/maigret/pull/3689
* Fix the GitCode check, the site answers 418 to Maigret's default request by @Franco944796 in https://github.com/soxoj/maigret/pull/3688
* Re-enable Kaggle: the check works again by @NovaCode37 in https://github.com/soxoj/maigret/pull/3257
* Fix false positives on 5 sites via presence markers (#3287, #3285, #3277, #3221, #3164) by @hakarrr in https://github.com/soxoj/maigret/pull/3699
* Fix Xing false negatives, consolidate merged OP.GG SEA regions by @hakarrr in https://github.com/soxoj/maigret/pull/3703
* Fix two false-positive checks: kanzenshuu login wall, uxlthemes soft-200 by @hakarrr in https://github.com/soxoj/maigret/pull/3698
* [LAPOINTE] Add 6 sites by @soxoj in https://github.com/soxoj/maigret/pull/3517
* [LAPOINTE] Add 19 sites by @soxoj in https://github.com/soxoj/maigret/pull/3529
* [LAPOINTE] Add 2 sites by @soxoj in https://github.com/soxoj/maigret/pull/3593
* [LAPOINTE] Add 15 sites by @soxoj in https://github.com/soxoj/maigret/pull/3686
* [LAPOINTE] Add 13 sites by @soxoj in https://github.com/soxoj/maigret/pull/3704
* Update sponsorship section in README by @soxoj in https://github.com/soxoj/maigret/pull/3719
* [LAPOINTE] Add 11 sites by @soxoj in https://github.com/soxoj/maigret/pull/3710
* [LAPOINTE] Add 4 sites by @soxoj in https://github.com/soxoj/maigret/pull/3716
* [LAPOINTE] Add 15 sites by @soxoj in https://github.com/soxoj/maigret/pull/3654
* [LAPOINTE] Add 281 sites by @soxoj in https://github.com/soxoj/maigret/pull/3523
* [LAPOINTE] Add 41 sites by @soxoj in https://github.com/soxoj/maigret/pull/3577
* [LAPOINTE] Add 647 sites by @soxoj in https://github.com/soxoj/maigret/pull/3637
* [LAPOINTE] Add 376 sites by @soxoj in https://github.com/soxoj/maigret/pull/3680
* Fix four bugs in the --submit flow: URL case, empty list answers, session leak, query in username by @hakarrr in https://github.com/soxoj/maigret/pull/3655
* Fix get_params landing in the probe URL path instead of its query by @hakarrr in https://github.com/soxoj/maigret/pull/3708
* Fix two data-handling bugs: payload braces and --parse mutation failures by @hakarrr in https://github.com/soxoj/maigret/pull/3661
* fix(cli): explain a malformed --db instead of falling back silently by @juliosuas in https://github.com/soxoj/maigret/pull/3591
* fix(sites): preserve explicit False and 0 overrides in MaigretSite.json by @aloneangel45 in https://github.com/soxoj/maigret/pull/3551
* Add confidence levels for found accounts and a --confidence flag by @soxoj in https://github.com/soxoj/maigret/pull/3562
* Aryion: check the user's gallery title instead of the status code by @niukanen1 in https://github.com/soxoj/maigret/pull/3733
* [LAPOINTE] Add 40 sites by @soxoj in https://github.com/soxoj/maigret/pull/3728
* [LAPOINTE] Add 5 sites by @soxoj in https://github.com/soxoj/maigret/pull/3736
* Fix three web app route defects: CSRF 500, live-scan permute, /api/sites speed by @hakarrr in https://github.com/soxoj/maigret/pull/3724
* [LAPOINTE] Add 25 sites by @soxoj in https://github.com/soxoj/maigret/pull/3750
* Disable the Spatial check: profile URLs return the marketing page by @niukanen1 in https://github.com/soxoj/maigret/pull/3752
* Make report export survive real scan results by @hakarrr in https://github.com/soxoj/maigret/pull/3723
* fix: keep the executor worker pool alive when a check is cancelled by @hakarrr in https://github.com/soxoj/maigret/pull/3727
* Require account title marker on numer.ai checks (#3749) by @DevCop95 in https://github.com/soxoj/maigret/pull/3759
* Require Mastodon lookup acct marker on mstdn.business checks (#3729) by @DevCop95 in https://github.com/soxoj/maigret/pull/3760
* Sync the French and Chinese READMEs with the English one by @soxoj in https://github.com/soxoj/maigret/pull/3761
* Unescape the GraphQL braces in four request payloads by @soxoj in https://github.com/soxoj/maigret/pull/3762
* Store three control usernames decoded instead of percent-encoded by @soxoj in https://github.com/soxoj/maigret/pull/3763
* Disable six dead or challenged sites, fix Redtube by @soxoj in https://github.com/soxoj/maigret/pull/3764
* Fix Instagram, 500px and Dumpor checks, read Weedmaps' block page as unknown by @soxoj in https://github.com/soxoj/maigret/pull/3765
* Fix Datalad and ASUSTOR, read six bot gates as unknown, disable 17 sites by @soxoj in https://github.com/soxoj/maigret/pull/3767
* Fix Bestweapon and YaPishu, read two bot gates as unknown, disable 13 sites by @soxoj in https://github.com/soxoj/maigret/pull/3766
* [LAPOINTE] Add 1 site by @soxoj in https://github.com/soxoj/maigret/pull/3773
* Add 95 MyBB and Discuz! forums (depends on #3520) by @7677865466 in https://github.com/soxoj/maigret/pull/3527
* Add 22 sites (Dutch forums and others) by @7677865466 in https://github.com/soxoj/maigret/pull/3583
* Add 563 sites from a CrUX top-list sweep by @7677865466 in https://github.com/soxoj/maigret/pull/3526
* Add 642 DLE, Misskey and Chevereto sites (depends on #3521) by @7677865466 in https://github.com/soxoj/maigret/pull/3528
* Add 213 Dutch and Flemish forums by @7677865466 in https://github.com/soxoj/maigret/pull/3771
* Add 4,312 phpBB forums from a Common Crawl sweep by @7677865466 in https://github.com/soxoj/maigret/pull/3774
* Add 1,443 SMF forums from a Common Crawl sweep by @7677865466 in https://github.com/soxoj/maigret/pull/3778
* Add 1,323 Discourse forums from a Common Crawl sweep by @7677865466 in https://github.com/soxoj/maigret/pull/3780
* Add 1,200 Invision forums from a Common Crawl sweep by @7677865466 in https://github.com/soxoj/maigret/pull/3781
* Add 635 Flarum forums from a Common Crawl sweep by @7677865466 in https://github.com/soxoj/maigret/pull/3782
* Add 323 MyBB forums from a Common Crawl sweep by @7677865466 in https://github.com/soxoj/maigret/pull/3783
* Add 206 XenForo forums from a Common Crawl sweep by @7677865466 in https://github.com/soxoj/maigret/pull/3784
* Add 65 vBulletin forums from a Common Crawl sweep by @7677865466 in https://github.com/soxoj/maigret/pull/3785
* Link each README to the docs in its own language and add a Trendshift badge by @soxoj in https://github.com/soxoj/maigret/pull/3786
* build(deps): bump curl-cffi from 0.17.0 to 0.17.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3772
* [LAPOINTE] Add 30 sites by @soxoj in https://github.com/soxoj/maigret/pull/3791
* privetsochi.ru: check the Whois profile title instead of the status code by @niukanen1 in https://github.com/soxoj/maigret/pull/3788
* [LAPOINTE] Add 1 site by @soxoj in https://github.com/soxoj/maigret/pull/3793
* skeptikon.fr: probe the PeerTube accounts API instead of the HTML page by @niukanen1 in https://github.com/soxoj/maigret/pull/3792
* Report me.dm maintenance page as an error instead of a found account by @lumpen-mya in https://github.com/soxoj/maigret/pull/3790
* forex-bitcoin.com, malaysia-forex.com: send the cookie their browser check sets by @SX110903 in https://github.com/soxoj/maigret/pull/3755
* Memrise: check profiles on community-courses.memrise.com by @SX110903 in https://github.com/soxoj/maigret/pull/3754
* Re-enable five Russian sites that work again by @soxoj in https://github.com/soxoj/maigret/pull/3796
* Disable four sites behind an AWS WAF challenge by @soxoj in https://github.com/soxoj/maigret/pull/3795
* Disable twelve sites behind a login wall, a bot wall or gone by @soxoj in https://github.com/soxoj/maigret/pull/3797
* Disable ten sites behind a login wall or gone by @soxoj in https://github.com/soxoj/maigret/pull/3798
* dumskaya.net: anchor the check on the profile title instead of the ad banner by @niukanen1 in https://github.com/soxoj/maigret/pull/3799
* [LAPOINTE] Add 1 site by @soxoj in https://github.com/soxoj/maigret/pull/3801
* KharkovForum: re-enable on the XenForo member search by @niukanen1 in https://github.com/soxoj/maigret/pull/3802
* fix(cli): name unknown --site/--tags values and suggest close matches by @juliosuas in https://github.com/soxoj/maigret/pull/3589
* Pedsovet: anchor the check on the personal-page title by @juliosuas in https://github.com/soxoj/maigret/pull/3804
* Radiokot: add a presence marker and treat search flood control as an error by @juliosuas in https://github.com/soxoj/maigret/pull/3805
* submit: apply --timeout to the session --submit makes itself by @hakarrr in https://github.com/soxoj/maigret/pull/3738
* Stop dot segments in usernames climbing the profile path; decode pasted %-encoded names (#459) by @hakarrr in https://github.com/soxoj/maigret/pull/3694
* OpenNet: send the btime cookie and anchor on the publications section by @juliosuas in https://github.com/soxoj/maigret/pull/3803
* [LAPOINTE] Add 106 sites by @soxoj in https://github.com/soxoj/maigret/pull/3811
* VC.ru: check the blog page instead of the retired subsite search by @juliosuas in https://github.com/soxoj/maigret/pull/3807
* DTF: check the blog page instead of the retired subsite search by @juliosuas in https://github.com/soxoj/maigret/pull/3808
* RPGRussia: re-enable on the XenForo member search by @niukanen1 in https://github.com/soxoj/maigret/pull/3810
* Fix nineteen checks that read every username as found by @soxoj in https://github.com/soxoj/maigret/pull/3814
* curl_cffi: report a timeout as a timeout, send form payloads as form data by @hakarrr in https://github.com/soxoj/maigret/pull/3721
* Route activation requests through the scan's proxy by @hakarrr in https://github.com/soxoj/maigret/pull/3696
* Report suspended and parked sites as errors instead of found accounts by @hakarrr in https://github.com/soxoj/maigret/pull/3647
* [LAPOINTE] Add 91 sites by @soxoj in https://github.com/soxoj/maigret/pull/3821
* Medikforum: check the profile page instead of the retired forum search by @juliosuas in https://github.com/soxoj/maigret/pull/3817
* Pogovorim: check the profile page instead of the retired forum search by @juliosuas in https://github.com/soxoj/maigret/pull/3818
* fix(db): re-enable Hackenproof with the new /hackers/ profile URL by @Saber386 in https://github.com/soxoj/maigret/pull/3823
* fix(checking): report a failed activation as an error by @hakarrr in https://github.com/soxoj/maigret/pull/3816
* [LAPOINTE] Add 83 sites by @soxoj in https://github.com/soxoj/maigret/pull/3830
* Velog: check the public GraphQL user lookup instead of the profile status (#3826) by @juliosuas in https://github.com/soxoj/maigret/pull/3829
* Pass the request URL to socid_extractor when it accepts one by @7677865466 in https://github.com/soxoj/maigret/pull/3828
* Fix HackMD detection and treat 407 and 451 responses as errors by @hakarrr in https://github.com/soxoj/maigret/pull/3720
* Build the settings site tags without innerHTML by @soxoj in https://github.com/soxoj/maigret/pull/3768
* Keep Secure and host-only flags when importing cookies by @hakarrr in https://github.com/soxoj/maigret/pull/3769
* result: give MaigretCheckResult its own copy of tags, keywords and ids_data by @hakarrr in https://github.com/soxoj/maigret/pull/3847
* Add TabNews site by @0x52r in https://github.com/soxoj/maigret/pull/3838
* web: answer Stop instead of 500 once the scan's loop is closed by @hakarrr in https://github.com/soxoj/maigret/pull/3746
* Fix three false-positive site checks: Goldroyal claimed on a 404, ivrpa and Ariva claimed for every name (#3842, #3837, #3834) by @hakarrr in https://github.com/soxoj/maigret/pull/3845
* web: say so when a live scan's reports fail to build by @hakarrr in https://github.com/soxoj/maigret/pull/3748
* Report output: keep bracketed profile values in graph reports, and stop control characters corrupting XMind files by @hakarrr in https://github.com/soxoj/maigret/pull/3747
* Retry a site that answered 5xx, as TROUBLESHOOTING.md already promises by @qianeric-backup in https://github.com/soxoj/maigret/pull/3662
* Console output: survive a closed pipe and keep page text from driving the terminal by @hakarrr in https://github.com/soxoj/maigret/pull/3844
* Re-enable Upwork: the vanity profile page separates real accounts from made-up ones (#3813) by @hakarrr in https://github.com/soxoj/maigret/pull/3846
* [LAPOINTE] Add 231 sites by @soxoj in https://github.com/soxoj/maigret/pull/3855
* [LAPOINTE] Add 82 sites by @soxoj in https://github.com/soxoj/maigret/pull/3860
* Hot UKdeals, Chollometro: replace deleted test users by @7677865466 in https://github.com/soxoj/maigret/pull/3859
* Report Parklogic-parked domains as errors instead of found accounts by @Saber386 in https://github.com/soxoj/maigret/pull/3849
* Add Vinted (28 country sites) via member search by @7677865466 in https://github.com/soxoj/maigret/pull/3861
* fix(cli): name what is wrong with the reports directory by @hakarrr in https://github.com/soxoj/maigret/pull/3735
* Remove open.net.az at the owner's request by @soxoj in https://github.com/soxoj/maigret/pull/3863
* Skip the live Twitter test when Twitter refuses the CI runner by @soxoj in https://github.com/soxoj/maigret/pull/3862
* cli: fail when a search was asked for and nothing was checked by @hakarrr in https://github.com/soxoj/maigret/pull/3851
* Decode percent-encoded usernames taken from profile links (#459) by @kwy404 in https://github.com/soxoj/maigret/pull/3819
* build(deps-dev): bump mypy from 2.4.1 to 2.5.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3827
* Write data.json with LF newlines on every OS by @ifaizk5 in https://github.com/soxoj/maigret/pull/3553
* Skip DNS domain checks when --proxy is set by @ezherulutas in https://github.com/soxoj/maigret/pull/3841
* Detect usernames from links for sites with an unanchored regexCheck by @adityajai119 in https://github.com/soxoj/maigret/pull/3604
* fix(db): remove EuroFootball by @shihu173 in https://github.com/soxoj/maigret/pull/3820
* fix(db): remove Mama, www.marykay.ru and Astrogalaxy by @Saber386 in https://github.com/soxoj/maigret/pull/3824
* Hipforums: check the member autocomplete; remove Tproger (#3794) by @MannXo in https://github.com/soxoj/maigret/pull/3825
* [LAPOINTE] Add 547 sites by @soxoj in https://github.com/soxoj/maigret/pull/3883
* Web: fix report download links on Windows by @RLalithSeeker in https://github.com/soxoj/maigret/pull/3874
* feat(sites): Add Kompasiana by @syadsyaa in https://github.com/soxoj/maigret/pull/3881
* Report: count Niger as Niger, not Nigeria by @mubarizmuradov in https://github.com/soxoj/maigret/pull/3875
* Console tree: keep text that only starts like a list as text by @mubarizmuradov in https://github.com/soxoj/maigret/pull/3876
* Banner: show the commit for checkouts on Windows or in a path with spaces by @mubarizmuradov in https://github.com/soxoj/maigret/pull/3877
* fix(curl): keep an explicit proxy when NO_PROXY names the site by @hakarrr in https://github.com/soxoj/maigret/pull/3815
* Name the missing module in the startup ImportError by @hakarrr in https://github.com/soxoj/maigret/pull/3734
* Make XMind optional at import time and fail --xmind/--graph before the search by @hakarrr in https://github.com/soxoj/maigret/pull/3638
* Add tls_fingerprint to 139 sites that only answer a browser-like TLS handshake by @soxoj in https://github.com/soxoj/maigret/pull/3879
* Harden utils/: rank handling and argument validation in update_site_data, check_top_n, site_check and add_tags by @hakarrr in https://github.com/soxoj/maigret/pull/3658
* Add 97 sites with public profiles, repair 3 disabled ones by @7677865466 in https://github.com/soxoj/maigret/pull/3866
* Name the settings file and the key when its value is wrong by @hakarrr in https://github.com/soxoj/maigret/pull/3726
* utils: make check_engines.py and import_sites.py run again by @hakarrr in https://github.com/soxoj/maigret/pull/3868
* Fix Markdown report Last seen comparing dates as strings by @adityajai119 in https://github.com/soxoj/maigret/pull/3603
* WikiApiary: read the waiting page as an error; disable Opelclub by @RLalithSeeker in https://github.com/soxoj/maigret/pull/3873
* build(deps): bump svglib from 2.3.1 to 2.5.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3856
* build(deps): bump pypdf from 6.21.4 to 7.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3857
* Reports: hide _extractor, show extracted lists as lists in HTML and PDF by @7677865466 in https://github.com/soxoj/maigret/pull/3812
* Submit: enable, rename and keep the source of an updated site by @Cowboy9110 in https://github.com/soxoj/maigret/pull/3852
* Pin curl-cffi away from 0.17.1, it breaks tls_fingerprint sites by @soxoj in https://github.com/soxoj/maigret/pull/3889
* [LAPOINTE] Add 400 sites by @soxoj in https://github.com/soxoj/maigret/pull/3902
* Graph, Neo4j, XMind: leave out _extractor by @6sLOGAN78 in https://github.com/soxoj/maigret/pull/3890
* Add crackmes.one site by @b1trazor in https://github.com/soxoj/maigret/pull/3899
* Submit: find engine-based sites by domain and carry the checked engine over on update by @Cowboy9110 in https://github.com/soxoj/maigret/pull/3892
* Harden CLI filters, the database auto-updater and settings reading against bad input by @hakarrr in https://github.com/soxoj/maigret/pull/3652
* Fix the Markdown report: escape untrusted text, order last seen by date, render list fields as links by @hakarrr in https://github.com/soxoj/maigret/pull/3622
* Don't count a rejected username format towards the "Too many errors" warning by @Cowboy9110 in https://github.com/soxoj/maigret/pull/3893
* notify: survive a reader that closes the pipe by @hakarrr in https://github.com/soxoj/maigret/pull/3850
* Route the --ai request through --proxy by @hakarrr in https://github.com/soxoj/maigret/pull/3631
* xgm.guru: anchor the profile check on the page title and read a 403 as not found by @juliosuas in https://github.com/soxoj/maigret/pull/3898
* fix(cli): reject a --proxy value with no scheme or host by @juliosuas in https://github.com/soxoj/maigret/pull/3588
* Do not fetch PDF report images directly when --proxy is set by @S-Venky-06 in https://github.com/soxoj/maigret/pull/3897
* Remove otherkin.net at the owner's request by @soxoj in https://github.com/soxoj/maigret/pull/3903
* Re-enable 6 sites that pass the self-check again by @hakarrr in https://github.com/soxoj/maigret/pull/3649
* Leave similar-name guesses out of the TXT, CSV and XMind reports by @fluffydans in https://github.com/soxoj/maigret/pull/3904
* Send the --parse page fetch through --proxy by @Cowboy9110 in https://github.com/soxoj/maigret/pull/3895
* Add 22 sites, mostly French by @Cowboy9110 in https://github.com/soxoj/maigret/pull/3896
* [LAPOINTE] Add 332 sites by @soxoj in https://github.com/soxoj/maigret/pull/3917
* Add 100 PeerTube instances by @hakarrr in https://github.com/soxoj/maigret/pull/3919
* Reject a malformed --tor-proxy or --i2p-proxy at startup by @juliosuas in https://github.com/soxoj/maigret/pull/3925
* Don't take a link to a post or track for a username by @Mertbaturg in https://github.com/soxoj/maigret/pull/3912
* Report errors sent in the middle of an --ai reply by @fluffydans in https://github.com/soxoj/maigret/pull/3931
* Web: use the proxy and Cloudflare bypass given on the command line by @Cowboy9110 in https://github.com/soxoj/maigret/pull/3894
* Remove five entries whose sites no longer expose a username profile (#3794) by @hakarrr in https://github.com/soxoj/maigret/pull/3920
* Write per-username reports after Ctrl+C by @PettingFishV in https://github.com/soxoj/maigret/pull/3913
* Reports: show each value of a list field in XMind and Markdown by @fluffydans in https://github.com/soxoj/maigret/pull/3914
* Keep the CLI importable if socid_extractor moves HEADERS by @Cowboy9110 in https://github.com/soxoj/maigret/pull/3909
* Reject a --web port outside 1-65535 instead of crashing or binding another port by @juliosuas in https://github.com/soxoj/maigret/pull/3918
* [LAPOINTE] Add 367 sites by @soxoj in https://github.com/soxoj/maigret/pull/3947
* Web: leave similar-name guesses out of claimed profiles and found counts by @daTuzzo in https://github.com/soxoj/maigret/pull/3945
* Load a settings file that starts with a byte order mark by @GabrielMendesdc in https://github.com/soxoj/maigret/pull/3942
* Web: stop sending every found profile URL to Google by @Cowboy9110 in https://github.com/soxoj/maigret/pull/3943
* Likee: check the public profile detail endpoint instead of the profile page by @juliosuas in https://github.com/soxoj/maigret/pull/3940
* Escape Markdown in the summary of the Markdown report by @juliosuas in https://github.com/soxoj/maigret/pull/3938
* Reject an invalid timeout from a settings file the way --timeout is rejected by @juliosuas in https://github.com/soxoj/maigret/pull/3937
* BeReal: also match the preview-card og:image on profile pages by @juliosuas in https://github.com/soxoj/maigret/pull/3939
* Give the Docker Hub and test jobs only the token they need, and record each action's commit in actions.lock by @Totara-thib in https://github.com/soxoj/maigret/pull/3806
* Web: give report files names that Windows accepts by @GabrielMendesdc in https://github.com/soxoj/maigret/pull/3941
* Clean extracted lists and --parse output before printing them by @fluffydans in https://github.com/soxoj/maigret/pull/3948
* wer-weiss-was.de: check the HTML profile page instead of the Discourse JSON probe by @juliosuas in https://github.com/soxoj/maigret/pull/3968
* Simplify how profile links and page titles are matched by @Cowboy9110 in https://github.com/soxoj/maigret/pull/3962
* Refuse usernames with a slash on subdomain sites by @Cowboy9110 in https://github.com/soxoj/maigret/pull/3961
* Report an --input-file that is not UTF-8 instead of crashing by @juliosuas in https://github.com/soxoj/maigret/pull/3966
* Add 90 PeerTube instances by @hakarrr in https://github.com/soxoj/maigret/pull/3952
* fix(db_updater): say why a database download failed by @hakarrr in https://github.com/soxoj/maigret/pull/3970
* Fix five checks that read every username as found by @soxoj in https://github.com/soxoj/maigret/pull/3983
* build(deps): bump peter-evans/create-pull-request from 7.0.11 to 8.1.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3958
* Remove SeoClerks, a dead duplicate of seoclerk.com by @juliosuas in https://github.com/soxoj/maigret/pull/3900
* build(deps): bump docker/setup-buildx-action from 3.12.0 to 4.4.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3959
* fix(db): remove uID.me, which no longer serves public profiles by @Saber386 in https://github.com/soxoj/maigret/pull/3932
* build(deps): bump docker/setup-qemu-action from 3.7.0 to 4.4.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3956
* build(deps): bump peter-evans/dockerhub-description from 4.0.2 to 5.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3957
* web: keep report files in a per-user directory by @hakarrr in https://github.com/soxoj/maigret/pull/3926
* Tests: run the whole suite on Windows by @GabrielMendesdc in https://github.com/soxoj/maigret/pull/3971
* Fix Wikipedia check rejected because of the browser User-Agent by @nirravv in https://github.com/soxoj/maigret/pull/3923
* dorisday.net/forum: read the SiteGround bot challenge as an error by @ahmed3142 in https://github.com/soxoj/maigret/pull/3910
* Add Korean sites: Brunch, Baekjoon, Inflearn, Chzzk by @ohhyeongeun in https://github.com/soxoj/maigret/pull/3887
* fanvue.com: require the profile page marker instead of the status code by @juliosuas in https://github.com/soxoj/maigret/pull/3988
* Treat SiteGround sgcaptcha challenges as bot protection errors by @qianeric-backup in https://github.com/soxoj/maigret/pull/3915
* Install the PDF libraries only with maigret[pdf] by @soxoj in https://github.com/soxoj/maigret/pull/4005
* YandexReviews: match embedded publicId instead of stale og:title marker by @juliosuas in https://github.com/soxoj/maigret/pull/3995
* Name the unknown engine when a custom database doesn't load by @soxoj in https://github.com/soxoj/maigret/pull/4006
* Speed up the coverage run on Python 3.12 by @soxoj in https://github.com/soxoj/maigret/pull/4007
* Check for the profile itself on five sites instead of the status code by @Advait251206 in https://github.com/soxoj/maigret/pull/4001
* Update outdated profile markers on six sites by @Advait251206 in https://github.com/soxoj/maigret/pull/4003
* Fix five wiki checks that miss their own test account by @Advait251206 in https://github.com/soxoj/maigret/pull/4004
* Reject an unusable proxy_url or cookie_jar_file in a settings file by @juliosuas in https://github.com/soxoj/maigret/pull/3986
* Clean usernames and IDs before they go into the report summary by @fluffydans in https://github.com/soxoj/maigret/pull/3998
* Discourse and Gitea: read a login page as an error, not a profile by @soxoj in https://github.com/soxoj/maigret/pull/4009
* [LAPOINTE] Add 364 sites by @soxoj in https://github.com/soxoj/maigret/pull/4008
* Remove 131 sites that no longer exist by @soxoj in https://github.com/soxoj/maigret/pull/4011
* Report browser-check pages on four sites as errors by @Advait251206 in https://github.com/soxoj/maigret/pull/4000
* Check the saved web settings instead of trusting the file by @soxoj in https://github.com/soxoj/maigret/pull/4012
* Stop four top-500 checks from reporting every username as not found by @soxoj in https://github.com/soxoj/maigret/pull/3878
* Add 843 sites by @soxoj in https://github.com/soxoj/maigret/pull/4013
* Reject a username that is not valid UTF-8 instead of reporting no accounts by @juliosuas in https://github.com/soxoj/maigret/pull/3987
* Follow four sites that moved their profile pages by @Advait251206 in https://github.com/soxoj/maigret/pull/4002
* Read the login wall on two closed XenForo forums as an error by @soxoj in https://github.com/soxoj/maigret/pull/4042
* Leave ~/.netrc out of Maigret's requests by @Cowboy9110 in https://github.com/soxoj/maigret/pull/3963
* Web: add an optional password by @Cowboy9110 in https://github.com/soxoj/maigret/pull/3964
* Ignore db_update_meta_url from a settings.json in the current directory by @Arbab1308 in https://github.com/soxoj/maigret/pull/4018
* Let 0.6.7 and older use the current site database by @soxoj in https://github.com/soxoj/maigret/pull/4043
* Check for the pdf extra before the search, not after it by @soxoj in https://github.com/soxoj/maigret/pull/4044
* Ignore openai_api_base_url from a settings.json in the current directory by @soxoj in https://github.com/soxoj/maigret/pull/4045

## New Contributors
* @goranai made their first contribution in https://github.com/soxoj/maigret/pull/3416
* @qianeric-backup made their first contribution in https://github.com/soxoj/maigret/pull/3507
* @adityajai119 made their first contribution in https://github.com/soxoj/maigret/pull/3578
* @Franco944796 made their first contribution in https://github.com/soxoj/maigret/pull/3665
* @fanjiahe made their first contribution in https://github.com/soxoj/maigret/pull/3685
* @aloneangel45 made their first contribution in https://github.com/soxoj/maigret/pull/3551
* @lumpen-mya made their first contribution in https://github.com/soxoj/maigret/pull/3790
* @SX110903 made their first contribution in https://github.com/soxoj/maigret/pull/3755
* @Saber386 made their first contribution in https://github.com/soxoj/maigret/pull/3823
* @0x52r made their first contribution in https://github.com/soxoj/maigret/pull/3838
* @kwy404 made their first contribution in https://github.com/soxoj/maigret/pull/3819
* @ifaizk5 made their first contribution in https://github.com/soxoj/maigret/pull/3553
* @ezherulutas made their first contribution in https://github.com/soxoj/maigret/pull/3841
* @shihu173 made their first contribution in https://github.com/soxoj/maigret/pull/3820
* @MannXo made their first contribution in https://github.com/soxoj/maigret/pull/3825
* @RLalithSeeker made their first contribution in https://github.com/soxoj/maigret/pull/3874
* @syadsyaa made their first contribution in https://github.com/soxoj/maigret/pull/3881
* @mubarizmuradov made their first contribution in https://github.com/soxoj/maigret/pull/3875
* @Cowboy9110 made their first contribution in https://github.com/soxoj/maigret/pull/3852
* @6sLOGAN78 made their first contribution in https://github.com/soxoj/maigret/pull/3890
* @b1trazor made their first contribution in https://github.com/soxoj/maigret/pull/3899
* @S-Venky-06 made their first contribution in https://github.com/soxoj/maigret/pull/3897
* @fluffydans made their first contribution in https://github.com/soxoj/maigret/pull/3904
* @Mertbaturg made their first contribution in https://github.com/soxoj/maigret/pull/3912
* @PettingFishV made their first contribution in https://github.com/soxoj/maigret/pull/3913
* @daTuzzo made their first contribution in https://github.com/soxoj/maigret/pull/3945
* @GabrielMendesdc made their first contribution in https://github.com/soxoj/maigret/pull/3942
* @Totara-thib made their first contribution in https://github.com/soxoj/maigret/pull/3806
* @nirravv made their first contribution in https://github.com/soxoj/maigret/pull/3923
* @ahmed3142 made their first contribution in https://github.com/soxoj/maigret/pull/3910
* @ohhyeongeun made their first contribution in https://github.com/soxoj/maigret/pull/3887
* @Advait251206 made their first contribution in https://github.com/soxoj/maigret/pull/4001
* @Arbab1308 made their first contribution in https://github.com/soxoj/maigret/pull/4018

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.6.7...v0.6.8

## [0.6.7] - 2026-11-21

### Highlights

- **Over 10,000 live sites**: 10,335 of the 11,071 entries in the database are enabled.
- **Fewer false positives**: on random usernames, the share of sites reporting a nonexistent account fell from about 0.6% in late October to under 0.1%.
- **The Windows exe is built from the released code**, natively on Windows and with PDF support, so `-P` no longer fails with a RuntimeError.
- **Four crashes are gone**: a site entry without a check type aborted the whole scan, `--submit --db` failed on the last step of the dialog, `--stats` crashed on an empty database, and the AI analysis crashed on a non-UTF-8 terminal.
- **The web interface** no longer mixes up results: each username now gets a report built from its own run, and the Permute setting is applied.
- **Database auto-update no longer gets stuck**: a failed download used to block the next check for a day, and CI now verifies the metadata against the database.
- **Up to 318 forums and wikis** briefly relied on the HTTP status alone, which read as a found account; the database is repaired and every client picks that up by itself.
- **New `--diagnose`** explains why a site check behaves the way it does.
- **The startup banner shows the version**, and the commit too for installs from git.

## What's Changed
* Bump to 0.6.6 by @soxoj in https://github.com/soxoj/maigret/pull/3177
* docs: sync Simplified Chinese README with English by @lg114 in https://github.com/soxoj/maigret/pull/3181
* docs: update site count to 5900 after 0.6.6 by @soxoj in https://github.com/soxoj/maigret/pull/3182
* [LAPOINTE] Add 152 sites, a GitLab engine and a Gitea engine by @soxoj in https://github.com/soxoj/maigret/pull/3176
* [LAPOINTE] Add 72 sites by @soxoj in https://github.com/soxoj/maigret/pull/3183
* Disable Jigidi false-positive site by @juliosuas in https://github.com/soxoj/maigret/pull/3128
* Disable WikimapiaSearch false-positive site by @juliosuas in https://github.com/soxoj/maigret/pull/3131
* Disable Comedy false-positive site by @juliosuas in https://github.com/soxoj/maigret/pull/3133
* Disable Southklad false-positive site by @juliosuas in https://github.com/soxoj/maigret/pull/3135
* build(deps): bump yarl from 1.24.5 to 1.25.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3186
* build(deps-dev): bump pytest-rerunfailures from 16.6.1 to 16.7 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3188
* build(deps): bump xhtml2pdf from 0.2.19 to 0.2.20 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3189
* build(deps): bump platformdirs from 4.11.8 to 4.11.12 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3200
* [LAPOINTE] Add 25 sites by @soxoj in https://github.com/soxoj/maigret/pull/3185
* [LAPOINTE] Add 42 sites by @soxoj in https://github.com/soxoj/maigret/pull/3193
* [LAPOINTE] Add 6 sites by @soxoj in https://github.com/soxoj/maigret/pull/3195
* [LAPOINTE] Add 12 sites by @soxoj in https://github.com/soxoj/maigret/pull/3197
* Update README by @soxoj in https://github.com/soxoj/maigret/pull/3201
* build(deps): bump platformdirs from 4.11.12 to 4.12.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3218
* build(deps-dev): bump coverage from 7.16.1 to 7.16.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3217
* build(deps): bump xhtml2pdf from 0.2.20 to 0.2.21 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3212
* Drop the duplicate DB save that crashed --submit --db by @datrixlab in https://github.com/soxoj/maigret/pull/3122
* Fix --xmind crashing on Windows with a bad file descriptor by @ashvinctrl in https://github.com/soxoj/maigret/pull/3143
* File every site under its tag in the XMind report by @datrixlab in https://github.com/soxoj/maigret/pull/3147
* Respect --cookies-jar-file in --self-check by @datrixlab in https://github.com/soxoj/maigret/pull/3151
* Use web_interface_port from settings for --web without a port by @datrixlab in https://github.com/soxoj/maigret/pull/3180
* Fix Pychess false-positive check by @juliosuas in https://github.com/soxoj/maigret/pull/3100
* Fix Xing false-positive check by @juliosuas in https://github.com/soxoj/maigret/pull/3175
* build(deps): bump soupsieve from 2.9.2 to 2.10 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3205
* build(deps-dev): bump flake8 from 7.3.0 to 7.4.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3207
* build(deps): bump pypdf from 6.16.1 to 6.19.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3224
* build(deps): bump urllib3 from 2.7.0 to 2.8.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3225
* fix: default empty checkType to status_code to prevent scan crash by @ahron-prog in https://github.com/soxoj/maigret/pull/3216
* [LAPOINTE] Add 1 site by @soxoj in https://github.com/soxoj/maigret/pull/3199
* [LAPOINTE] Add 3 sites by @soxoj in https://github.com/soxoj/maigret/pull/3202
* [LAPOINTE] Add 76 sites by @soxoj in https://github.com/soxoj/maigret/pull/3204
* [LAPOINTE] Add 79 sites by @soxoj in https://github.com/soxoj/maigret/pull/3208
* [LAPOINTE] Add 335 sites by @soxoj in https://github.com/soxoj/maigret/pull/3214
* [LAPOINTE] Add 730 sites by @soxoj in https://github.com/soxoj/maigret/pull/3219
* [LAPOINTE] Add 403 sites by @soxoj in https://github.com/soxoj/maigret/pull/3220
* [LAPOINTE] Add 25 sites by @soxoj in https://github.com/soxoj/maigret/pull/3222
* [LAPOINTE] Add 64 sites by @soxoj in https://github.com/soxoj/maigret/pull/3223
* build(deps): bump platformdirs from 4.12.1 to 4.12.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3228
* build(deps-dev): bump mypy from 2.3.1 to 2.4.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3229
* build(deps): bump markupsafe from 3.0.3 to 3.0.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3230
* build(deps): bump platformdirs from 4.12.2 to 4.12.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3235
* [LAPOINTE] Add 9 sites by @soxoj in https://github.com/soxoj/maigret/pull/3227
* [LAPOINTE] Add 69 sites by @soxoj in https://github.com/soxoj/maigret/pull/3231
* [LAPOINTE] Add 70 sites by @soxoj in https://github.com/soxoj/maigret/pull/3234
* [LAPOINTE] Add 4 sites by @soxoj in https://github.com/soxoj/maigret/pull/3238
* [LAPOINTE] Add 3 sites by @soxoj in https://github.com/soxoj/maigret/pull/3240
* Update sponsorship section in README by @soxoj in https://github.com/soxoj/maigret/pull/3244
* build(deps-dev): bump pytest-httpserver from 1.1.5 to 1.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3241
* build(deps): bump aiohttp from 3.14.3 to 3.14.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3242
* build(deps-dev): bump black from 26.5.1 to 26.10.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3239
* build(deps): bump multidict from 6.7.1 to 6.9.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3237
* build(deps): bump werkzeug from 3.1.6 to 3.1.9 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3236
* Fix Planetaexcel false-positive check by @rubenmarcus in https://github.com/soxoj/maigret/pull/3209
* [LAPOINTE] Add 5 sites by @soxoj in https://github.com/soxoj/maigret/pull/3245
* [LAPOINTE] Add 62 sites by @soxoj in https://github.com/soxoj/maigret/pull/3210
* Give thirteen Mastodon instances their own probe back by @soxoj in https://github.com/soxoj/maigret/pull/3247
* Route the database auto-update through --proxy by @7487 in https://github.com/soxoj/maigret/pull/3109
* Load a --db URL through --proxy by @NovaCode37 in https://github.com/soxoj/maigret/pull/3243
* fix: keep the AI analysis from crashing on a non-UTF-8 stdout by @ntdatt812 in https://github.com/soxoj/maigret/pull/3096
* Fix database saves mutating live site detectors by @Sushanth012 in https://github.com/soxoj/maigret/pull/3184
* Disable CGTrader behind AWS WAF challenge by @drakeo338 in https://github.com/soxoj/maigret/pull/3198
* Improve graph visualization and readability by @Sushanth012 in https://github.com/soxoj/maigret/pull/2947
* Fix FL.ru false-positive check by @paoValle in https://github.com/soxoj/maigret/pull/3263
* test: remove Google Play dependency from feature check test by @Cha-Imaa in https://github.com/soxoj/maigret/pull/3252
* Fix literal regex characters in profile URL templates by @dailyun in https://github.com/soxoj/maigret/pull/3261
* Fix UTF-8 BOM handling in batch input files and stdin by @dailyun in https://github.com/soxoj/maigret/pull/3262
* build(deps): bump aiohttp from 3.14.4 to 3.14.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3264
* build(deps): bump platformdirs from 4.12.3 to 4.12.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3255
* build(deps): bump certifi from 2026.7.22 to 2026.10.18 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3288
* build(deps): bump xhtml2pdf from 0.2.21 to 0.2.26 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3283
* build(deps-dev): bump black from 26.10.0 to 26.10.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3265
* Fix the Telegram check: require a profile marker, not just a non-404 body by @paoValle in https://github.com/soxoj/maigret/pull/3281
* [LAPOINTE] Add 5 sites by @soxoj in https://github.com/soxoj/maigret/pull/3276
* [LAPOINTE] Add 66 sites by @soxoj in https://github.com/soxoj/maigret/pull/3279
* build(deps): bump certifi from 2026.10.18 to 2026.10.19 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3290
* build(deps): bump pypdf from 6.19.0 to 6.21.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3291
* [LAPOINTE] Add 17 sites by @soxoj in https://github.com/soxoj/maigret/pull/3292
* Update sponsorship section in README by @soxoj in https://github.com/soxoj/maigret/pull/3293
* build(deps): bump reportlab from 5.0.1 to 5.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3295
* build(deps): bump python-bidi from 0.6.11 to 0.6.12 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3296
* build(deps): bump xhtml2pdf from 0.2.26 to 0.2.27 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3297
* build(deps): bump certifi from 2026.10.19 to 2026.10.23 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3300
* build(deps): bump xhtml2pdf from 0.2.27 to 0.2.28 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3307
* build(deps-dev): bump pytest-asyncio from 1.4.0 to 1.4.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3309
* build(deps): bump curl-cffi from 0.16.3 to 0.17.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3308
* Fix officiating false positive after forum migration by @juliosuas in https://github.com/soxoj/maigret/pull/3304
* [LAPOINTE] Add 285 sites by @soxoj in https://github.com/soxoj/maigret/pull/3301
* Update sponsorship section in README by @soxoj in https://github.com/soxoj/maigret/pull/3313
* Update sponsorship image in translated READMEs by @soxoj in https://github.com/soxoj/maigret/pull/3322
* build(deps): bump arabic-reshaper from 3.0.1 to 3.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3332
* build(deps): bump pypdf from 6.21.2 to 6.21.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3329
* build(deps-dev): bump pytest-asyncio from 1.4.1 to 1.4.1.post1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3328
* build(deps-dev): bump mypy from 2.4.0 to 2.4.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3317
* build(deps-dev): bump pytest from 9.1.1 to 9.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3316
* Fix username extraction with capturing groups by @bingdongni in https://github.com/soxoj/maigret/pull/3325
* fix: restore site_check.py maigret mode and remove dead code by @duriantaco in https://github.com/soxoj/maigret/pull/3315
* Fix FilmWeb false-positive check after 404 marker removal by @niukanen1 in https://github.com/soxoj/maigret/pull/3321
* [LAPOINTE] Add 105 sites by @soxoj in https://github.com/soxoj/maigret/pull/3312
* [LAPOINTE] Add 63 sites by @soxoj in https://github.com/soxoj/maigret/pull/3326
* [LAPOINTE] Add 5 sites by @soxoj in https://github.com/soxoj/maigret/pull/3330
* [LAPOINTE] Add 8 sites by @soxoj in https://github.com/soxoj/maigret/pull/3333
* [LAPOINTE] Add 274 sites by @soxoj in https://github.com/soxoj/maigret/pull/3320
* Don't default checkType for sites that have an engine by @soxoj in https://github.com/soxoj/maigret/pull/3346
* Let 303 engine entries use their engine's check again by @soxoj in https://github.com/soxoj/maigret/pull/3347
* [LAPOINTE] Add 95 sites by @soxoj in https://github.com/soxoj/maigret/pull/3345
* [LAPOINTE] Add 138 sites by @soxoj in https://github.com/soxoj/maigret/pull/3338
* [LAPOINTE] Add 143 sites by @soxoj in https://github.com/soxoj/maigret/pull/3343
* Drop the last 15 engine checkType overrides, disable 6 dead entries by @soxoj in https://github.com/soxoj/maigret/pull/3350
* Tell --diagnose what to do when status_code answers everyone by @soxoj in https://github.com/soxoj/maigret/pull/3351
* Only suggest dropping status_code when the fake name came back found by @soxoj in https://github.com/soxoj/maigret/pull/3353
* Fail tests when an engine entry overrides checkType without markers by @soxoj in https://github.com/soxoj/maigret/pull/3354
* Fix Fredmiranda false-positive: update profile check markers by @hakarrr in https://github.com/soxoj/maigret/pull/3340
* Disable Dalnoboi check: phpBB3 forum removed, search endpoint 404s for all usernames by @hakarrr in https://github.com/soxoj/maigret/pull/3342
* Fix 5 and disable 30 sites that claim any username by @soxoj in https://github.com/soxoj/maigret/pull/3356
* Fix Soobshestva and disable 3 sites that claim any username by @soxoj in https://github.com/soxoj/maigret/pull/3358
* Skip usernames with a dot on 6 sites that claim them by @soxoj in https://github.com/soxoj/maigret/pull/3360
* fix(utils): let profile URL regexps accept a trailing slash, query or fragment by @kevin9327 in https://github.com/soxoj/maigret/pull/3344
* fix: correct Radioscanner false-positive detection by @kalyani137 in https://github.com/soxoj/maigret/pull/3339
* Fix CTAN check that claims any username by @Yash121l in https://github.com/soxoj/maigret/pull/3362
* Build the Windows exe natively instead of through Wine by @soxoj in https://github.com/soxoj/maigret/pull/3378
* Build the exe from the checkout, with PDF reports and newer actions by @soxoj in https://github.com/soxoj/maigret/pull/3380
* Drop the outdated roadmap from the development docs by @soxoj in https://github.com/soxoj/maigret/pull/3383
* [LAPOINTE] Add 114 sites by @soxoj in https://github.com/soxoj/maigret/pull/3373
* [LAPOINTE] Add 75 sites by @soxoj in https://github.com/soxoj/maigret/pull/3377
* Fix OpenSea false positives by checking the profile title by @kevin9327 in https://github.com/soxoj/maigret/pull/3371
* Disable Freelance.habr check: service permanently shut down by @DevCop95 in https://github.com/soxoj/maigret/pull/3367
* Disable Freelance.habr (service closed) and Rusfishing (JS bot check) by @delilzagros in https://github.com/soxoj/maigret/pull/3375
* Require a user object in the GitLab API response by @Yash121l in https://github.com/soxoj/maigret/pull/3370
* Tighten Bambu Lab Forum check to real profile answers by @niukanen1 in https://github.com/soxoj/maigret/pull/3372
* Add bunq.me via its profile API (supports nested requestPayload) by @7677865466 in https://github.com/soxoj/maigret/pull/3334
* [LAPOINTE] Add 151 sites by @soxoj in https://github.com/soxoj/maigret/pull/3391
* [LAPOINTE] Add 81 sites by @soxoj in https://github.com/soxoj/maigret/pull/3398
* [LAPOINTE] Add 109 sites by @soxoj in https://github.com/soxoj/maigret/pull/3401
* [LAPOINTE] Add 101 sites by @soxoj in https://github.com/soxoj/maigret/pull/3408
* Require profile title marker on Rlocman vBulletin checks by @DevCop95 in https://github.com/soxoj/maigret/pull/3386
* Tighten and disable Starsonice and Terminatorium behind Strazh JS challenge by @DevCop95 in https://github.com/soxoj/maigret/pull/3388
* Disable Tripster: tripster.ru/{username}/ no longer resolves profiles (#3251) by @Tanzeel0Hussain in https://github.com/soxoj/maigret/pull/3387
* Re-enable Kaggle and Ccmixter (verified healed) by @delilzagros in https://github.com/soxoj/maigret/pull/3389
* Add crates.io via its public user API by @delilzagros in https://github.com/soxoj/maigret/pull/3390
* Flag geo-block and maintenance pages on 3 sites, disable freelansim.ru by @delilzagros in https://github.com/soxoj/maigret/pull/3395
* Fix Weforum check to require a real profile marker by @niukanen1 in https://github.com/soxoj/maigret/pull/3396
* Fix Ccdi false positive: replace status_code with content markers by @hakarrr in https://github.com/soxoj/maigret/pull/3399
* Classify qna.center bot-protection wall as an error by @hakarrr in https://github.com/soxoj/maigret/pull/3341
* fix(web): build each per-username report from its own results by @yang11235 in https://github.com/soxoj/maigret/pull/3392
* fix(report): skip graph nodes for usernames with no claimed accounts by @yang11235 in https://github.com/soxoj/maigret/pull/3393
* fix(web): apply the Permute setting to web searches by @yang11235 in https://github.com/soxoj/maigret/pull/3394
* Fix --stats crash on empty or fully disabled databases by @hakarrr in https://github.com/soxoj/maigret/pull/3403
* Bind the test fixtures to free localhost ports by @hakarrr in https://github.com/soxoj/maigret/pull/3404
* Render normalized tags correctly in markdown/AI report headers by @hakarrr in https://github.com/soxoj/maigret/pull/3405
* Close the per-search event loop in the web background search by @hakarrr in https://github.com/soxoj/maigret/pull/3406
* Keep unparseable dates out of the report's first-seen field by @hakarrr in https://github.com/soxoj/maigret/pull/3407
* ci: bump actions/* to current majors (checkout/setup-python/upload-artifact v7, codeql v4) by @TianHengZhuang in https://github.com/soxoj/maigret/pull/3385
* build(deps-dev): bump pytest-asyncio from 1.4.1.post1 to 1.5.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3400
* Fix Roblox check that stopped finding anyone by @soxoj in https://github.com/soxoj/maigret/pull/3409
* Disable 5 sites that claim any username by @soxoj in https://github.com/soxoj/maigret/pull/3410
* Allow response headers longer than 8190 bytes by @soxoj in https://github.com/soxoj/maigret/pull/3411
* Ask for random usernames when checking a site in CONTRIBUTING by @soxoj in https://github.com/soxoj/maigret/pull/3413
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/3414
* Keep db_meta.json in step with data.json and retry failed DB downloads by @soxoj in https://github.com/soxoj/maigret/pull/3419
* fix: retain omitted dictionary-valued engine defaults by @hakarrr in https://github.com/soxoj/maigret/pull/3421
* fix: retain configured defaults after worker exceptions by @hakarrr in https://github.com/soxoj/maigret/pull/3423
* fix: detect balanced self-check disabled-flag changes by @hakarrr in https://github.com/soxoj/maigret/pull/3425
* fix: require conclusive controls before disabled-site recovery by @hakarrr in https://github.com/soxoj/maigret/pull/3427
* Fix nine false positives found by a full-base run with random usernames by @soxoj in https://github.com/soxoj/maigret/pull/3442
* [LAPOINTE] Add 249 sites by @soxoj in https://github.com/soxoj/maigret/pull/3452
* [LAPOINTE] Add 70 sites by @soxoj in https://github.com/soxoj/maigret/pull/3418
* Update the site count to 10,000+ and drop it from the crypto example by @soxoj in https://github.com/soxoj/maigret/pull/3463
* [LAPOINTE] Add 14 sites by @soxoj in https://github.com/soxoj/maigret/pull/3461
* Disable sanatorii and RussianFI checks (#3190, #3294) by @DevCop95 in https://github.com/soxoj/maigret/pull/3458
* Disable WOW Circle checks behind a login wall by @niukanen1 in https://github.com/soxoj/maigret/pull/3462
* Show the version in the startup banner, with the commit for git builds by @soxoj in https://github.com/soxoj/maigret/pull/3465
* Fix three more false positives that answer the same way for any username by @soxoj in https://github.com/soxoj/maigret/pull/3464
* Re-enable 26 sites that work again by @soxoj in https://github.com/soxoj/maigret/pull/3467
* [LAPOINTE] Add 162 sites by @soxoj in https://github.com/soxoj/maigret/pull/3466
* Re-enable Udemy, Yumpu, Strava (verified healed) by @MRashad01 in https://github.com/soxoj/maigret/pull/3160
* [LAPOINTE] Add 8 sites by @soxoj in https://github.com/soxoj/maigret/pull/3471
* [LAPOINTE] Add 32 sites by @soxoj in https://github.com/soxoj/maigret/pull/3475
* [LAPOINTE] Add 558 sites by @soxoj in https://github.com/soxoj/maigret/pull/3476

## New Contributors
* @lg114 made their first contribution in https://github.com/soxoj/maigret/pull/3181
* @datrixlab made their first contribution in https://github.com/soxoj/maigret/pull/3122
* @ahron-prog made their first contribution in https://github.com/soxoj/maigret/pull/3216
* @rubenmarcus made their first contribution in https://github.com/soxoj/maigret/pull/3209
* @7487 made their first contribution in https://github.com/soxoj/maigret/pull/3109
* @NovaCode37 made their first contribution in https://github.com/soxoj/maigret/pull/3243
* @drakeo338 made their first contribution in https://github.com/soxoj/maigret/pull/3198
* @paoValle made their first contribution in https://github.com/soxoj/maigret/pull/3263
* @Cha-Imaa made their first contribution in https://github.com/soxoj/maigret/pull/3252
* @dailyun made their first contribution in https://github.com/soxoj/maigret/pull/3261
* @bingdongni made their first contribution in https://github.com/soxoj/maigret/pull/3325
* @duriantaco made their first contribution in https://github.com/soxoj/maigret/pull/3315
* @niukanen1 made their first contribution in https://github.com/soxoj/maigret/pull/3321
* @hakarrr made their first contribution in https://github.com/soxoj/maigret/pull/3340
* @kevin9327 made their first contribution in https://github.com/soxoj/maigret/pull/3344
* @kalyani137 made their first contribution in https://github.com/soxoj/maigret/pull/3339
* @Yash121l made their first contribution in https://github.com/soxoj/maigret/pull/3362
* @DevCop95 made their first contribution in https://github.com/soxoj/maigret/pull/3367
* @delilzagros made their first contribution in https://github.com/soxoj/maigret/pull/3375
* @Tanzeel0Hussain made their first contribution in https://github.com/soxoj/maigret/pull/3387
* @yang11235 made their first contribution in https://github.com/soxoj/maigret/pull/3392
* @TianHengZhuang made their first contribution in https://github.com/soxoj/maigret/pull/3385
* @MRashad01 made their first contribution in https://github.com/soxoj/maigret/pull/3160

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.6.6...v0.6.7

## [0.6.6] - 2026-09-18

### Highlights

The site database has doubled: 2611 enabled sites in 0.6.5, 5203 now.

`--input-file` reads identifiers from a file, one per line, instead of
listing them all on the command line (#3085).

The Windows binary is attached to the release page itself (#3048). Until now
it was published only on a rolling nightly tag, so the build sitting next to
a release was not the build made from it.

The README and the documentation have been translated into French (#3166).
The translated docs are live at https://maigret.readthedocs.io/fr/latest/.

## What's Changed
* Bump to 0.6.5 by @soxoj in https://github.com/soxoj/maigret/pull/3014
* Add a website link to the snap metadata by @soxoj in https://github.com/soxoj/maigret/pull/3017
* Drop the zero-width joiner from the snap summary by @soxoj in https://github.com/soxoj/maigret/pull/3022
* [LAPOINTE] Add 3 sites by @soxoj in https://github.com/soxoj/maigret/pull/3023
* [LAPOINTE] Disable fuzzies.wtf by @soxoj in https://github.com/soxoj/maigret/pull/3025
* Detect status-code checks in --submit fallback by @juliosuas in https://github.com/soxoj/maigret/pull/3024
* [LAPOINTE] Add 13 sites by @soxoj in https://github.com/soxoj/maigret/pull/3027
* build(deps): bump platformdirs from 4.11.3 to 4.11.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3030
* XenForo: count the Hebrew and Persian login notice as presence by @soxoj in https://github.com/soxoj/maigret/pull/3029
* [LAPOINTE] Add 12 sites by @soxoj in https://github.com/soxoj/maigret/pull/3028
* fix: keep every cookie of a domain when importing a cookies.txt by @ashvinctrl in https://github.com/soxoj/maigret/pull/3031
* Fixes of false positives by @soxoj in https://github.com/soxoj/maigret/pull/3032
* [LAPOINTE] Add 17 sites by @soxoj in https://github.com/soxoj/maigret/pull/3033
* [LAPOINTE] Add 16 sites and a Vanilla engine by @soxoj in https://github.com/soxoj/maigret/pull/3034
* [LAPOINTE] Add 13 sites by @soxoj in https://github.com/soxoj/maigret/pull/3043
* Document the snap as an installation method by @soxoj in https://github.com/soxoj/maigret/pull/3042
* Drop the update_sitesmd console script by @soxoj in https://github.com/soxoj/maigret/pull/3041
* Document pipx as an installation method by @soxoj in https://github.com/soxoj/maigret/pull/3040
* [LAPOINTE] Add 14 sites by @soxoj in https://github.com/soxoj/maigret/pull/3038
* [LAPOINTE] Add 7 sites by @soxoj in https://github.com/soxoj/maigret/pull/3037
* Fix rendering of non-string identity values by @Sushanth012 in https://github.com/soxoj/maigret/pull/3039
* fix: update HackerNews extraction to use HTML page to avoid API timeout issues by @kaifcodec in https://github.com/soxoj/maigret/pull/2958
* Fail with a clear message when the reports directory cannot be created by @soxoj in https://github.com/soxoj/maigret/pull/3047
* Attach the Windows binary to published releases by @soxoj in https://github.com/soxoj/maigret/pull/3048
* Document the release process, with a Chinese translation by @soxoj in https://github.com/soxoj/maigret/pull/3049
* build(deps): bump curl-cffi from 0.16.1 to 0.16.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3053
* build(deps): bump platformdirs from 4.11.4 to 4.11.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3054
* [LAPOINTE] Add 7 sites by @soxoj in https://github.com/soxoj/maigret/pull/3052
* Respect --dns-resolver in --self-check by @mayukhband-141 in https://github.com/soxoj/maigret/pull/3026
* fix: keep the startup banners from crashing on a non-UTF-8 stdout by @ntdatt812 in https://github.com/soxoj/maigret/pull/3050
* Fix Cash App URL matching in recursive search by @Sushanth012 in https://github.com/soxoj/maigret/pull/3051
* Fix graph reports for non-string identity values by @apoorvdarshan in https://github.com/soxoj/maigret/pull/3046
* [LAPOINTE] Add 11 sites by @soxoj in https://github.com/soxoj/maigret/pull/3057
* Keep result lines from crashing on a non-UTF-8 stdout by @ntdatt812 in https://github.com/soxoj/maigret/pull/3056
* build(deps-dev): bump coverage from 7.15.4 to 7.16.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3061
* [LAPOINTE] Add 3 sites by @soxoj in https://github.com/soxoj/maigret/pull/3063
* [LAPOINTE] Add 235 sites by @soxoj in https://github.com/soxoj/maigret/pull/3067
* build(deps): bump platformdirs from 4.11.5 to 4.11.6 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3077
* build(deps): bump pypdf from 6.15.0 to 6.16.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3068
* [LAPOINTE] Add 140 sites and a MediaWiki engine by @soxoj in https://github.com/soxoj/maigret/pull/3069
* [LAPOINTE] Add 24 sites by @soxoj in https://github.com/soxoj/maigret/pull/3071
* [LAPOINTE] Add 9 sites by @soxoj in https://github.com/soxoj/maigret/pull/3074
* [LAPOINTE] Add 101 sites by @soxoj in https://github.com/soxoj/maigret/pull/3076
* Change links to the online website by @soxoj in https://github.com/soxoj/maigret/pull/3079
* [LAPOINTE] Add 93 sites by @soxoj in https://github.com/soxoj/maigret/pull/3078
* Add a privacy page and a code signing note by @soxoj in https://github.com/soxoj/maigret/pull/3081
* [LAPOINTE] Add 16 sites by @soxoj in https://github.com/soxoj/maigret/pull/3082
* [LAPOINTE] Add 75 sites by @soxoj in https://github.com/soxoj/maigret/pull/3084
* Put OSINT in the snap listing and document the metadata step by @soxoj in https://github.com/soxoj/maigret/pull/3083
* Remove redundant direct asgiref dependency by @Sushanth012 in https://github.com/soxoj/maigret/pull/3070
* Percent-encode the username when building a site's probe URL by @ashvinctrl in https://github.com/soxoj/maigret/pull/3064
* [LAPOINTE] Add 299 sites by @soxoj in https://github.com/soxoj/maigret/pull/3086
* Read identifiers from a file with --input-file by @soxoj in https://github.com/soxoj/maigret/pull/3085
* [LAPOINTE] Move 395 Discourse sites to the DiscourseJson engine by @soxoj in https://github.com/soxoj/maigret/pull/3089
* build(deps): bump platformdirs from 4.11.6 to 4.11.7 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3091
* build(deps-dev): bump pytest-rerunfailures from 16.6 to 16.6.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3092
* build(deps): bump curl-cffi from 0.16.2 to 0.16.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3093
* build(deps): bump xhtml2pdf from 0.2.17 to 0.2.18 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3094
* build(deps): bump lxml from 6.1.2 to 6.1.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3095
* [LAPOINTE] Add 413 sites by @soxoj in https://github.com/soxoj/maigret/pull/3090
* [LAPOINTE] Add 86 sites by @soxoj in https://github.com/soxoj/maigret/pull/3087
* [LAPOINTE] Add 81 sites by @soxoj in https://github.com/soxoj/maigret/pull/3099
* build(deps): bump reportlab from 4.5.1 to 5.0.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3106
* [LAPOINTE] Add MediaWikiJson engines and move 164 wikis onto them by @soxoj in https://github.com/soxoj/maigret/pull/3101
* Create CITATION.cff by @mwakidenis in https://github.com/soxoj/maigret/pull/3098
* Update README with sponsor details by @soxoj in https://github.com/soxoj/maigret/pull/3110
* [LAPOINTE] Add 379 sites by @soxoj in https://github.com/soxoj/maigret/pull/3113
* Fix scan statistics leaking between sites by @Sushanth012 in https://github.com/soxoj/maigret/pull/3105
* Fix social.tchncs.de false-positive check by @juliosuas in https://github.com/soxoj/maigret/pull/3111
* [LAPOINTE] Add 4 sites by @soxoj in https://github.com/soxoj/maigret/pull/3120
* Let a site override an engine field instead of losing it by @soxoj in https://github.com/soxoj/maigret/pull/3107
* [LAPOINTE] Add 57 sites by @soxoj in https://github.com/soxoj/maigret/pull/3144
* [LAPOINTE] Add 12 sites by @soxoj in https://github.com/soxoj/maigret/pull/3145
* Add shared Mastodon engine with accounts/lookup urlProbe by @juliosuas in https://github.com/soxoj/maigret/pull/3121
* Update sponsorship section in README by @soxoj in https://github.com/soxoj/maigret/pull/3153
* build(deps): bump platformdirs from 4.11.7 to 4.11.8 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3158
* Update README by @soxoj in https://github.com/soxoj/maigret/pull/3159
* [LAPOINTE] Add 168 sites by @soxoj in https://github.com/soxoj/maigret/pull/3152
* [LAPOINTE] Add 54 sites by @soxoj in https://github.com/soxoj/maigret/pull/3149
* Add a French translation of the README and the docs by @soxoj in https://github.com/soxoj/maigret/pull/3166
* [LAPOINTE] Add 133 sites and a Lemmy engine by @soxoj in https://github.com/soxoj/maigret/pull/3162
* build(deps): bump pyinstaller from 6.22.2 to 6.22.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3170
* build(deps): bump xhtml2pdf from 0.2.18 to 0.2.19 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3169
* [LAPOINTE] Add 5 sites by @soxoj in https://github.com/soxoj/maigret/pull/3168
* build(deps-dev): bump coverage from 7.16.0 to 7.16.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3172
* [LAPOINTE] Add 8 sites by @soxoj in https://github.com/soxoj/maigret/pull/3171
* Rework the database statistics by @soxoj in https://github.com/soxoj/maigret/pull/3097
* [LAPOINTE] Add 4 sites by @soxoj in https://github.com/soxoj/maigret/pull/3104
* [LAPOINTE] Add 17 sites by @soxoj in https://github.com/soxoj/maigret/pull/3148
* [LAPOINTE] Add 46 sites by @soxoj in https://github.com/soxoj/maigret/pull/3155
* [LAPOINTE] Add 20 sites by @soxoj in https://github.com/soxoj/maigret/pull/3157
* Stop reporting blocked LinkedIn responses as free usernames by @soxoj in https://github.com/soxoj/maigret/pull/3173

## New Contributors
* @mayukhband-141 made their first contribution in https://github.com/soxoj/maigret/pull/3026
* @ntdatt812 made their first contribution in https://github.com/soxoj/maigret/pull/3050
* @apoorvdarshan made their first contribution in https://github.com/soxoj/maigret/pull/3046
* @mwakidenis made their first contribution in https://github.com/soxoj/maigret/pull/3098

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.6.5...v0.6.6

## [0.6.5] - 2026-08-25

### Highlights

Searches no longer fail on a read-only installation. Every run used to end
with an unconditional write of the sites database back into the package
directory, so on a distro package, a snap or `/nix/store` it exited with
`PermissionError` and status 1 — after the report had already been written.
The write is gone; the only remaining one goes to `~/.maigret`. Affects
`--no-autoupdate` and offline runs, which is what the documentation
recommends for containers, CI and air-gapped machines. Landed as part of
#2973, whose title mentions only the activation tokens.

## What's Changed
* Bump to 0.6.4 by @soxoj in https://github.com/soxoj/maigret/pull/2960
* Fix SOCKS5 proxy scheme mismatch between the two HTTP transports by @felicabrera in https://github.com/soxoj/maigret/pull/2966
* build(deps): bump pyinstaller from 6.21.0 to 6.22.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2964
* Fix ReverbNation false-positive check by @juliosuas in https://github.com/soxoj/maigret/pull/2929
* Link to the new socid-extractor documentation by @felicabrera in https://github.com/soxoj/maigret/pull/2967
* Add "Fork me on GitHub" ribbon to web interface by @soxoj in https://github.com/soxoj/maigret/pull/2969
* build(deps): bump platformdirs from 4.11.1 to 4.11.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2970
* Update of README by @soxoj in https://github.com/soxoj/maigret/pull/2971
* Fix dev release holding the Latest marker and shadowing branch names by @felicabrera in https://github.com/soxoj/maigret/pull/2963
* fix: update HuggingFace URL to API endpoint for accurate profile extractions by @kaifcodec in https://github.com/soxoj/maigret/pull/2957
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2972
* Keep runtime activation tokens out of the sites database by @soxoj in https://github.com/soxoj/maigret/pull/2973
* Move snapcraft.yaml to snap/ and migrate to core24 by @soxoj in https://github.com/soxoj/maigret/pull/2975
* Add system settings path and document offline test runs by @soxoj in https://github.com/soxoj/maigret/pull/2974
* Declare python-dateutil as a direct dependency by @soxoj in https://github.com/soxoj/maigret/pull/2977
* build(deps): bump aiohttp-socks from 0.11.0 to 0.12.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2978
* build(deps-dev): bump pytest-rerunfailures from 16.4 to 16.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2979
* build(deps): bump platformdirs from 4.11.2 to 4.11.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2980
* Add VNOI, a competitive programming platform in Vietnam by @USERGITHUB1234567 in https://github.com/soxoj/maigret/pull/2965
* feat: add 6 Chinese sites with presence markers (fixes #2634 v2) by @zsxh1990 in https://github.com/soxoj/maigret/pull/2902
* build(deps): update chardet requirement from >=7.5.1 to >=7.6.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2983
* build(deps-dev): bump mypy from 2.3.0 to 2.3.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2982
* build(deps): bump svglib from 2.1.0 to 2.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2981
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2986
* Remove opensuse.txt by @soxoj in https://github.com/soxoj/maigret/pull/2993
* Add 8 sites by @soxoj in https://github.com/soxoj/maigret/pull/2990
* Add 4 sites by @soxoj in https://github.com/soxoj/maigret/pull/2996
* Fix diagnostic database loading on Windows by @Sushanth012 in https://github.com/soxoj/maigret/pull/2992
* build(deps): bump pyinstaller from 6.22.0 to 6.22.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2987
* build(deps): bump pyinstaller from 6.22.1 to 6.22.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2999
* build(deps-dev): bump pytest-rerunfailures from 16.5 to 16.6 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2998
* Add 13 sites by @soxoj in https://github.com/soxoj/maigret/pull/2997
* Add 9 sites by @soxoj in https://github.com/soxoj/maigret/pull/3001
* Add 29 sites by @soxoj in https://github.com/soxoj/maigret/pull/3006
* build(deps): bump lxml from 6.1.1 to 6.1.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3005
* build(deps): bump curl-cffi from 0.16.0 to 0.16.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/3004
* Add 14 sites by @soxoj in https://github.com/soxoj/maigret/pull/3009
* fix: write report files with an explicit utf-8 encoding by @ashvinctrl in https://github.com/soxoj/maigret/pull/3007
* Disable ForumJizni false-positive check by @Sushanth012 in https://github.com/soxoj/maigret/pull/2991
* Add Coddy and Codédex by @locsucc in https://github.com/soxoj/maigret/pull/2995
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/3011
* False negatives by @soxoj in https://github.com/soxoj/maigret/pull/3012

## New Contributors
* @USERGITHUB1234567 made their first contribution in https://github.com/soxoj/maigret/pull/2965
* @locsucc made their first contribution in https://github.com/soxoj/maigret/pull/2995

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.6.4...v0.6.5


## [0.6.4] - 2026-08-11

## What's Changed
* Bump to 0.6.3 by @soxoj in https://github.com/soxoj/maigret/pull/2863
* fix: explicit SKIPPED status for Tor/I2P/DNS sites when no proxy is configured by @mvanhorn in https://github.com/soxoj/maigret/pull/2815
* chore: clean up imports and replace list()[0] with next(iter()) by @odanilosalve in https://github.com/soxoj/maigret/pull/2816
* build(deps-dev): bump mypy from 2.2.0 to 2.3.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2865
* build(deps): bump asgiref from 3.11.1 to 3.12.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2868
* Fix site checks: 2 fixed, 1 new added + proton activation method by @soxoj in https://github.com/soxoj/maigret/pull/2869
* Improve CONTRIBUTING.md by @soxoj in https://github.com/soxoj/maigret/pull/2871
* build(deps-dev): bump coverage from 7.15.1 to 7.15.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2875
* fix: reduce false positives for non-ASCII (Chinese) usernames + add CSDN site by @aznikline in https://github.com/soxoj/maigret/pull/2876
* Add 21 new sites by @soxoj in https://github.com/soxoj/maigret/pull/2878
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2879
* Enrichment via socid_extractor url mutations by @soxoj in https://github.com/soxoj/maigret/pull/2880
* build(deps): bump platformdirs from 4.10.0 to 4.10.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2885
* build(deps): bump yarl from 1.24.2 to 1.24.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2883
* build(deps): bump soupsieve from 2.8.4 to 2.9 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2884
* Fix site checks: 6 fixed, 4 disabled, 1 dead deleted by @soxoj in https://github.com/soxoj/maigret/pull/2887
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2889
* Add QQ search via qq_id id type; per-site encoding config by @soxoj in https://github.com/soxoj/maigret/pull/2890
* Add support of Bilibili by @soxoj in https://github.com/soxoj/maigret/pull/2891
* Updated AI report prompt for analysis and default model by @soxoj in https://github.com/soxoj/maigret/pull/2888
* Tag 2210 sites by country and topic by @soxoj in https://github.com/soxoj/maigret/pull/2892
* Add 11 sites by @soxoj in https://github.com/soxoj/maigret/pull/2893
* build(deps): bump aiohttp from 3.14.1 to 3.14.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2895
* build(deps): bump pillow from 12.2.0 to 12.3.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2896
* build(deps): bump soupsieve from 2.9 to 2.9.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2900
* build(deps): bump certifi from 2026.6.17 to 2026.7.22 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2899
* build(deps): bump platformdirs from 4.10.1 to 4.11.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2898
* build(deps): bump aiohttp from 3.14.2 to 3.14.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2903
* build(deps): bump pypdf from 6.13.3 to 6.14.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2904
* Fix site checks: 3 fixed, 2 dead deleted by @soxoj in https://github.com/soxoj/maigret/pull/2909
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2910
* fix: don't let the SUPPORTED_IDS branch re-add a rejected 'username' value by @ashvinctrl in https://github.com/soxoj/maigret/pull/2907
* fix: block SSRF / local-file reads via report image URLs during PDF generation by @ashvinctrl in https://github.com/soxoj/maigret/pull/2908
* Fix site checks: 9 fixed, 1 disabled by @soxoj in https://github.com/soxoj/maigret/pull/2914
* [ImgBot] Optimize images by @imgbot[bot] in https://github.com/soxoj/maigret/pull/2912
* fix: disable PulmonaryHypertensionNews (false-positive) by @zsxh1990 in https://github.com/soxoj/maigret/pull/2917
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2921
* Web interface update: live scan, settings perseistence, history, nagi… by @soxoj in https://github.com/soxoj/maigret/pull/2925
* fix: don't let the SUPPORTED_IDS branch re-add a rejected username in extract_ids_from_page by @Sanjays2402 in https://github.com/soxoj/maigret/pull/2924
* Fix Omg.lol false-positive check by @ccyyy1023 in https://github.com/soxoj/maigret/pull/2922
* build(deps-dev): bump coverage from 7.15.2 to 7.15.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2934
* build(deps): bump cryptography from 48.0.1 to 50.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2932
* build(deps): bump svglib from 2.0.2 to 2.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2933
* build(deps): bump curl-cffi from 0.15.0 to 0.16.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2931
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2935
* Sponsorship details update in README by @soxoj in https://github.com/soxoj/maigret/pull/2939
* build(deps-dev): bump coverage from 7.15.3 to 7.15.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2946
* build(deps): bump soupsieve from 2.9.1 to 2.9.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2945
* build(deps): update chardet requirement from >=7.4.3 to >=7.5.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2944
* build(deps): bump pypdf from 6.14.2 to 6.15.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2943
* Fix Instapaper false-positive check by @felicabrera in https://github.com/soxoj/maigret/pull/2937
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2949
* Fix XMind reports for modern readers by @juliosuas in https://github.com/soxoj/maigret/pull/2930
* build(deps): bump platformdirs from 4.11.0 to 4.11.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2951
* Improved documentation, added quick link to deploy Maigret web to Readme by @soxoj in https://github.com/soxoj/maigret/pull/2952
* Update sponsorship information by @soxoj in https://github.com/soxoj/maigret/pull/2953
* fix: retry transient network/proxy errors in site checkers by @soxoj in https://github.com/soxoj/maigret/pull/2954
* Fix site checks: 9 fixed, 4 disabled; git hook update by @soxoj in https://github.com/soxoj/maigret/pull/2956

## New Contributors
* @mvanhorn made their first contribution in https://github.com/soxoj/maigret/pull/2815
* @zsxh1990 made their first contribution in https://github.com/soxoj/maigret/pull/2917
* @Sanjays2402 made their first contribution in https://github.com/soxoj/maigret/pull/2924
* @ccyyy1023 made their first contribution in https://github.com/soxoj/maigret/pull/2922
* @felicabrera made their first contribution in https://github.com/soxoj/maigret/pull/2937

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.6.3...v0.6.4

## [0.6.3] - 2026-07-13

## What's Changed
* Bump to 0.6.2 by @soxoj in https://github.com/soxoj/maigret/pull/2827
* fix: remove malformed type attribute from html tag in PDF template by @yyq1043-cloud in https://github.com/soxoj/maigret/pull/2806
* build(deps-dev): bump pytest-rerunfailures from 16.3 to 16.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2829
* build(deps-dev): bump coverage from 7.14.3 to 7.15.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2831
* build(deps): bump typing-extensions from 4.15.0 to 4.16.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2832
* Sponsorship update by @soxoj in https://github.com/soxoj/maigret/pull/2833
* Fix site checks: 6 fixed, 1 disabled by @soxoj in https://github.com/soxoj/maigret/pull/2834
* Fix site checks: 13 fixed, 7 disabled + CN sites by @soxoj in https://github.com/soxoj/maigret/pull/2835
* Fix site checks: 82 fixed, 11 disabled + DiscourseJson engine by @soxoj in https://github.com/soxoj/maigret/pull/2836
* Add 10 new sites by @soxoj in https://github.com/soxoj/maigret/pull/2839
* Add 5 new sites by @soxoj in https://github.com/soxoj/maigret/pull/2840
* Update sponsor info by @soxoj in https://github.com/soxoj/maigret/pull/2841
* Update README with sponsor info by @soxoj in https://github.com/soxoj/maigret/pull/2854
* build(deps-dev): bump mypy from 2.1.0 to 2.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2844
* fix(data): tag Pixwox with cf_firewall so --cloudflare-bypass triggers by @tgalery in https://github.com/soxoj/maigret/pull/2847
* Fix site checks: 14 fixed, 5 disabled by @soxoj in https://github.com/soxoj/maigret/pull/2860
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2861
* build(deps-dev): bump coverage from 7.15.0 to 7.15.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2862

## New Contributors
* @tgalery made their first contribution in https://github.com/soxoj/maigret/pull/2847

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.6.2...v0.6.3

## [0.6.2] - 2026-07-01

## What's Changed
* Bump to 0.6.1 by @soxoj in https://github.com/soxoj/maigret/pull/2661
* Document Tor/proxy usage, add Advanced usage docs section (closes #544) by @soxoj in https://github.com/soxoj/maigret/pull/2663
* fix(checking): reject URLs and emails extracted as usernames by @soxoj in https://github.com/soxoj/maigret/pull/2673
* fix(Instagram): refresh rate-limit marker for stale Login title by @soxoj in https://github.com/soxoj/maigret/pull/2674
* build(deps-dev): bump black from 26.3.1 to 26.5.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2676
* build(deps): bump aiodns from 4.0.0 to 4.0.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2677
* build(deps-dev): bump tuna from 0.5.13 to 0.5.15 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2683
* build(deps): bump lxml from 6.1.0 to 6.1.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2681
* build(deps-dev): bump black from 26.5.0 to 26.5.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2680
* Added donation links by @soxoj in https://github.com/soxoj/maigret/pull/2686
* fix(web): sanitize username in report file paths to prevent path traversal by @sebastiondev in https://github.com/soxoj/maigret/pull/2678
* Added 3 sites by @soxoj in https://github.com/soxoj/maigret/pull/2687
* build(deps): bump yarl from 1.23.0 to 1.24.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2685
* Windows version improvements and docs by @soxoj in https://github.com/soxoj/maigret/pull/2690
* Enhance README with AI profiling and analysis details by @soxoj in https://github.com/soxoj/maigret/pull/2691
* build(deps): bump aiodns from 4.0.3 to 4.0.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2684
* build(deps): bump idna from 3.15 to 3.16 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2692
* build(deps): bump certifi from 2026.4.22 to 2026.5.20 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2689
* Add docs FAQ for top search queries; document translation workflow by @soxoj in https://github.com/soxoj/maigret/pull/2694
* Fix docs build: dedup link targets, gate SVG badges to HTML by @soxoj in https://github.com/soxoj/maigret/pull/2695
* build(deps-dev): bump pytest-rerunfailures from 16.2 to 16.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2698
* Fix Chinese name false positives: add CJK regexCheck to 27 sites (#2633) by @soxoj in https://github.com/soxoj/maigret/pull/2699
* Add Cloudflare bypass (FlareSolverr) support to web UI + docs by @soxoj in https://github.com/soxoj/maigret/pull/2700
* build(deps): bump soupsieve from 2.8.3 to 2.8.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2697
* feature: add keywords parameter and filter by its matching #979 by @dmarakom6 in https://github.com/soxoj/maigret/pull/2702
* build(deps): bump socid-extractor from 0.0.28 to 0.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2703
* build(deps-dev): bump pytest-asyncio from 1.3.0 to 1.4.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2704
* build(deps-dev): bump coverage from 7.14.0 to 7.14.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2705
* build(deps): bump platformdirs from 4.9.6 to 4.10.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2708
* Docker build workflow: update README in DockerHub, change order of labels by @soxoj in https://github.com/soxoj/maigret/pull/2712
* Dockerhub build update by @soxoj in https://github.com/soxoj/maigret/pull/2713
* build(deps): bump idna from 3.16 to 3.17 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2711
* Fix site checks: 4 fixed, 1 disabled by @soxoj in https://github.com/soxoj/maigret/pull/2715
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2716
* Fix DNS resolver failures: classify aiodns errors, add --dns-resolver threaded fallback (#2688) by @soxoj in https://github.com/soxoj/maigret/pull/2717
* Graceful Ctrl+C + error UX improvements by @soxoj in https://github.com/soxoj/maigret/pull/2719
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2720
* Fix site checks: 1 fixed, 8 disabled, 2 added by @soxoj in https://github.com/soxoj/maigret/pull/2722
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2723
* Added sponsor logo and text to the README files by @soxoj in https://github.com/soxoj/maigret/pull/2728
* Added sponsor logo and CLI proxy recommendation by @soxoj in https://github.com/soxoj/maigret/pull/2729
* refactor: update query for leetcode by @kaifcodec in https://github.com/soxoj/maigret/pull/2727
* Sponsorship text update for README by @soxoj in https://github.com/soxoj/maigret/pull/2730
* refactor: update instagram entry structure by @kaifcodec in https://github.com/soxoj/maigret/pull/2731
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2733
* build(deps): bump aiohttp from 3.13.5 to 3.14.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2736
* Update PDF dependency for web variant by @7677865466 in https://github.com/soxoj/maigret/pull/2739
* build(deps): bump idna from 3.17 to 3.18 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2735
* Warn on engine dict merge conflicts by @puneetdixit200 in https://github.com/soxoj/maigret/pull/2737
* Fix site checks: 2 fixed, 2 disabled by @soxoj in https://github.com/soxoj/maigret/pull/2745
* Refactor error detection and username extraction by @ashton-andersonaap in https://github.com/soxoj/maigret/pull/2701
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2747
* fix: update_site() now replaces list element instead of local variable by @ashvinctrl in https://github.com/soxoj/maigret/pull/2751
* build(deps): bump aiohttp from 3.14.0 to 3.14.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2748
* fix: pass value v not key k to is_country_tag in generate_report_context by @ashvinctrl in https://github.com/soxoj/maigret/pull/2753
* Add Tor entries for Whonix Forum and Stacker News by @nyxst4ck in https://github.com/soxoj/maigret/pull/2755
* build(deps): bump pypdf from 6.10.2 to 6.12.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2767
* Fix async activation retry handling by @fancyboi999 in https://github.com/soxoj/maigret/pull/2765
* build(deps-dev): bump pytest from 9.0.3 to 9.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2772
* build(deps): bump pyinstaller from 6.20.0 to 6.21.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2773
* fix(data): fix absence string for myjane by @0xseal in https://github.com/soxoj/maigret/pull/2770
* build(deps): bump cryptography from 46.0.7 to 48.0.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2775
* build(deps): bump pypdf from 6.12.0 to 6.13.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2776
* build(deps): bump svglib from 1.6.0 to 2.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2777
* Add AI Wiki links by @soxoj in https://github.com/soxoj/maigret/pull/2778
* build(deps): bump svglib from 2.0.0 to 2.0.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2782
* docs: fix typos by @juliosuas in https://github.com/soxoj/maigret/pull/2779
* build(deps): bump certifi from 2026.5.20 to 2026.6.17 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2781
* Fix HackerNews and Rajce.net false positives by @Ashley-996 in https://github.com/soxoj/maigret/pull/2780
* build(deps): bump svglib from 2.0.1 to 2.0.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2783
* build(deps): bump pypdf from 6.13.0 to 6.13.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2784
* Update README with sponsorship details by @soxoj in https://github.com/soxoj/maigret/pull/2785
* ORCID support by @soxoj in https://github.com/soxoj/maigret/pull/2786
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2787
* Fix error-percentage rounding tripping thresholds at whole-percent granularity by @jichaowang02-lang in https://github.com/soxoj/maigret/pull/2788
* Code cleanup and refactoring after ponytail audit by @soxoj in https://github.com/soxoj/maigret/pull/2789
* build(deps-dev): bump pytest from 9.1.0 to 9.1.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2793
* test: cover #2666 TODO-test paths (cookie_jar, extract_ids_from_results) by @aznikline in https://github.com/soxoj/maigret/pull/2795
* build(deps): update stem requirement from >=1.8.1 to >=1.8.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2790
* build(deps): update chardet requirement from >=5.0.0 to >=7.4.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2797
* refactor: drop dead 'if not dictionary' guards across report paths by @aznikline in https://github.com/soxoj/maigret/pull/2796
* build(deps-dev): bump coverage from 7.14.1 to 7.14.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2798
* build(deps): update requests-futures requirement from >=1.0.0 to >=1.0.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2794
* build(deps): update mock requirement from >=4.0.3 to >=5.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2791
* build(deps): update future requirement from >=0.18.3 to >=1.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2792
* Refactor sponsor section in README.md by @soxoj in https://github.com/soxoj/maigret/pull/2799
* Add archive.org and archive.is links to profile URL blocks by @yyq1043-cloud in https://github.com/soxoj/maigret/pull/2803
* Fix get_dict_ascii_tree ignoring new_line=False by @jichaowang02-lang in https://github.com/soxoj/maigret/pull/2805
* Compare raw error percentage against threshold (don't round before the check) by @jichaowang02-lang in https://github.com/soxoj/maigret/pull/2809
* Fix URLMatcher eating leading host characters (unescaped dots in www./m. prefix) by @jichaowang02-lang in https://github.com/soxoj/maigret/pull/2808
* fix: preserve report error reasons by @Sushanth012 in https://github.com/soxoj/maigret/pull/2802
* Add Neo4j Cypher export (--neo4j) by @thunderstornX in https://github.com/soxoj/maigret/pull/2774
* Added docs for Neo4j integration by @soxoj in https://github.com/soxoj/maigret/pull/2818
* Make include-tag site filter case-insensitive (match the exclude filter) by @jichaowang02-lang in https://github.com/soxoj/maigret/pull/2811
* build(deps): bump python-bidi from 0.6.10 to 0.6.11 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2825
* Fix site checks: 6 fixed, 5 disabled by @soxoj in https://github.com/soxoj/maigret/pull/2826

## New Contributors
* @sebastiondev made their first contribution in https://github.com/soxoj/maigret/pull/2678
* @dmarakom6 made their first contribution in https://github.com/soxoj/maigret/pull/2702
* @kaifcodec made their first contribution in https://github.com/soxoj/maigret/pull/2727
* @7677865466 made their first contribution in https://github.com/soxoj/maigret/pull/2739
* @puneetdixit200 made their first contribution in https://github.com/soxoj/maigret/pull/2737
* @ashton-andersonaap made their first contribution in https://github.com/soxoj/maigret/pull/2701
* @ashvinctrl made their first contribution in https://github.com/soxoj/maigret/pull/2751
* @nyxst4ck made their first contribution in https://github.com/soxoj/maigret/pull/2755
* @fancyboi999 made their first contribution in https://github.com/soxoj/maigret/pull/2765
* @0xseal made their first contribution in https://github.com/soxoj/maigret/pull/2770
* @Ashley-996 made their first contribution in https://github.com/soxoj/maigret/pull/2780
* @jichaowang02-lang made their first contribution in https://github.com/soxoj/maigret/pull/2788
* @aznikline made their first contribution in https://github.com/soxoj/maigret/pull/2795
* @yyq1043-cloud made their first contribution in https://github.com/soxoj/maigret/pull/2803
* @Sushanth012 made their first contribution in https://github.com/soxoj/maigret/pull/2802
* @thunderstornX made their first contribution in https://github.com/soxoj/maigret/pull/2774

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.6.1...v0.6.2

## [0.6.1] - 2026-05-15

## What's Changed
* build(deps): bump pypdf from 6.9.2 to 6.10.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2512
* Fix duplicate attribute initialization in SimpleAiohttpChecker.__init__ by @MichaelMVS in https://github.com/soxoj/maigret/pull/2513
* Support Python 3.14 in tests by @soxoj in https://github.com/soxoj/maigret/pull/2515
* build(deps-dev): bump tuna from 0.5.11 to 0.5.13 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2516
* build(deps): bump lxml from 6.0.3 to 6.0.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2519
* build(deps): bump chardet from 7.4.1 to 7.4.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2517
* build(deps-dev): bump mypy from 1.20.0 to 1.20.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2518
* build(deps): bump pillow from 12.1.1 to 12.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2520
* build(deps): bump chardet from 7.4.2 to 7.4.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2521
* build(deps): bump pypdf from 6.10.0 to 6.10.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2527
* Checks fixes by @soxoj in https://github.com/soxoj/maigret/pull/2528
* Update of Readme and documentation by @soxoj in https://github.com/soxoj/maigret/pull/2514
* build(deps): bump lxml from 6.0.4 to 6.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2533
* Fix site checks: recover 6 CF sites via tls_fingerprint, 500px GraphQ… by @soxoj in https://github.com/soxoj/maigret/pull/2535
* fix site checks: 14 sites → ip_reputation, 7 disabled, 5 dead deleted by @soxoj in https://github.com/soxoj/maigret/pull/2536
* Fix site checks: 4 fixed, 14 → ip_reputation, 8 disabled, 5 dead deleted by @soxoj in https://github.com/soxoj/maigret/pull/2537
* Fix site checks: 3 fixed, 2 → ip_reputation, 7 disabled, 1 dead deleted by @soxoj in https://github.com/soxoj/maigret/pull/2539
* Add 3 crypto sites (Polymarket, Zora, Revolut.me), added crypto inves… by @soxoj in https://github.com/soxoj/maigret/pull/2538
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2541
* Fix site checks: 3 fixed, 2 → ip_reputation, 7 disabled, 1 dead deleted by @soxoj in https://github.com/soxoj/maigret/pull/2543
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2545
* Add OnlyFans with activation mechanism; updated site ranks by @soxoj in https://github.com/soxoj/maigret/pull/2546
* build(deps-dev): bump mypy from 1.20.1 to 1.20.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2547
* build(deps): bump idna from 3.11 to 3.12 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2548
* Fix site checks: 3 → ip_reputation, 10 fixed, 6 disabled, 2 dead deleted by @soxoj in https://github.com/soxoj/maigret/pull/2549
* Fix site checks: 12 fixed, 19 disabled; add new protection tags by @soxoj in https://github.com/soxoj/maigret/pull/2550
* build(deps): bump certifi from 2026.2.25 to 2026.4.22 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2552
* AI mode by @soxoj in https://github.com/soxoj/maigret/pull/2529
* Fix site checks: 4 → ip_reputation, 9 fixed, 16 disabled, 3 dead dele… by @soxoj in https://github.com/soxoj/maigret/pull/2555
* Fix Google Cloud Shell launch by @soxoj in https://github.com/soxoj/maigret/pull/2557
* build(deps): bump pyinstaller from 6.19.0 to 6.20.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2554
* build(deps): bump idna from 3.12 to 3.13 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2553
* test: loosen executor timing upper bounds for slower CI by @juliosuas in https://github.com/soxoj/maigret/pull/2558
* Fix site checks: 5 fixed; readme fix by @soxoj in https://github.com/soxoj/maigret/pull/2562
* Add Docker web image with multi-stage building by @soxoj in https://github.com/soxoj/maigret/pull/2564
* Fix site checks: 7 fixed, 1 disabled by @soxoj in https://github.com/soxoj/maigret/pull/2565
* Fix site checks: 5 fixed, 4 disabled; fix UA leak bug by @soxoj in https://github.com/soxoj/maigret/pull/2569
* build(deps): bump arabic-reshaper from 3.0.0 to 3.0.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2573
* Add site checks: 18 new sites by @soxoj in https://github.com/soxoj/maigret/pull/2575
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2576
* build(deps): bump reportlab from 4.4.10 to 4.5.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2578
* Fix ID extraction crash when regex groups are optional by @egrezeli in https://github.com/soxoj/maigret/pull/2572
* Update CONTRIBUTING.md with instructions for developers by @soxoj in https://github.com/soxoj/maigret/pull/2589
* Fix outdated Google Colab setup and dependency installation by @SayanDey322 in https://github.com/soxoj/maigret/pull/2591
* fix: disable RomanticCollection check by @juliosuas in https://github.com/soxoj/maigret/pull/2588
* docs: add Simplified Chinese (zh-CN) README translation by @whtis in https://github.com/soxoj/maigret/pull/2606
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2607
* Improve startup error message for missing dependencies by @SayanDey322 in https://github.com/soxoj/maigret/pull/2593
* Modernize python package workflow by @SayanDey322 in https://github.com/soxoj/maigret/pull/2594
* Fix site checks: 8 → ip_reputation, 6 fixed, 9 disabled, 1 dead deleted by @soxoj in https://github.com/soxoj/maigret/pull/2611
* Reddit fix by @soxoj in https://github.com/soxoj/maigret/pull/2614
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2615
* Fix site checks: 7 fixed, 1 disabled, 1 dead deleted by @soxoj in https://github.com/soxoj/maigret/pull/2616
* Fixed duplicates of YouTube and Periscope by @soxoj in https://github.com/soxoj/maigret/pull/2618
* Fix network graph height to be viewport-responsive instead of fixed 750px by @SayanDey322 in https://github.com/soxoj/maigret/pull/2590
* Add web interface tests by @soxoj in https://github.com/soxoj/maigret/pull/2619
* refactor:reduces the cognitive complexity of get_ai_analysis by @odanilosalve in https://github.com/soxoj/maigret/pull/2581
* AI mode documentation by @soxoj in https://github.com/soxoj/maigret/pull/2620
* build(deps): bump python-bidi from 0.6.7 to 0.6.9 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2622
* build(deps-dev): bump mypy from 1.20.2 to 2.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2625
* Cloudflare bypass webgate by @soxoj in https://github.com/soxoj/maigret/pull/2628
* Fix context field using class instead of instance in error handling by @disappear00 in https://github.com/soxoj/maigret/pull/2627
* Add test for CheckError bug by @soxoj in https://github.com/soxoj/maigret/pull/2631
* Update download badge links in README.md by @soxoj in https://github.com/soxoj/maigret/pull/2636
* fix(security): harden /reports path containment via send_from_directory by @aaronjmars in https://github.com/soxoj/maigret/pull/2635
* build(deps-dev): bump coverage from 7.13.5 to 7.14.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2638
* build(deps): bump idna from 3.13 to 3.14 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2639
* Update links to the community Telegram bot by @soxoj in https://github.com/soxoj/maigret/pull/2641
* build(deps): bump urllib3 from 2.6.3 to 2.7.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2642
* build(deps-dev): bump mypy from 2.0.0 to 2.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2644
* Refresh stale Duolingo usernameClaimed sample (blue → duolingo) by @razbenya in https://github.com/soxoj/maigret/pull/2650
* Fix linktr.ee detector (status_code, not stale message check) by @razbenya in https://github.com/soxoj/maigret/pull/2649
* Apply --proxy to CurlCffiChecker (tls_fingerprint sites) by @razbenya in https://github.com/soxoj/maigret/pull/2648
* Refresh stale Gravatar usernameClaimed sample (blue → automattic) by @razbenya in https://github.com/soxoj/maigret/pull/2651
* Add regression tests for CurlCffiChecker proxy forwarding (#2648 follow-up) by @razbenya in https://github.com/soxoj/maigret/pull/2652
* build(deps): bump idna from 3.14 to 3.15 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2647
* build(deps): bump reportlab from 4.5.0 to 4.5.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2645
* build(deps): bump requests from 2.33.1 to 2.34.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2656
* build(deps-dev): bump pytest-rerunfailures from 16.1 to 16.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2654
* build(deps): bump python-bidi from 0.6.9 to 0.6.10 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2655
* Make xhtml2pdf optional, fix install on Linux without libcairo by @soxoj in https://github.com/soxoj/maigret/pull/2659
* build(deps): bump requests from 2.34.1 to 2.34.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2658
* Fix site checks: 2 fixed, 3 disabled; add Faceit; fix utils import by @soxoj in https://github.com/soxoj/maigret/pull/2660

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.6.0...v0.6.1

## [0.6.0] - 2025-04-10

## What's Changed
* Updated workflows: added 3.13 to test, updated pypi upload by @soxoj in https://github.com/soxoj/maigret/pull/2111
* Bump pypdf from 5.1.0 to 6.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2122
* Bump coverage from 7.9.2 to 7.10.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2117
* Bump soupsieve from 2.6 to 2.7 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2118
* Bump mock from 5.1.0 to 5.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2116
* Bump pytest-asyncio from 1.0.0 to 1.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2114
* Bump pytest-cov from 6.0.0 to 6.2.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2115
* Bump xhtml2pdf from 0.2.16 to 0.2.17 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2149
* Bump requests from 2.32.4 to 2.32.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2165
* Bump lxml from 5.3.0 to 6.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2146
* Bump aiodns from 3.2.0 to 3.5.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2148
* Bump alive-progress from 3.2.0 to 3.3.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2145
* Bump certifi from 2025.6.15 to 2025.8.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2147
* Disabled some sites giving false positive results by @soxoj in https://github.com/soxoj/maigret/pull/2170
* Bump flask from 3.1.1 to 3.1.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2175
* Bump pyinstaller from 6.11.1 to 6.15.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2174
* Bump mypy from 1.14.1 to 1.17.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2173
* Bump pytest from 8.3.4 to 8.4.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2172
* Bump flake8 from 7.1.1 to 7.3.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2171
* Bump aiohttp from 3.12.14 to 3.12.15 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2181
* Bump coverage from 7.10.3 to 7.10.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2180
* Bump psutil from 6.1.1 to 7.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2179
* Bump lxml from 6.0.0 to 6.0.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2178
* Bump multidict from 6.6.3 to 6.6.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2177
* Bump soupsieve from 2.7 to 2.8 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2185
* Bump typing-extensions from 4.14.1 to 4.15.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2182
* Bump python-bidi from 0.6.3 to 0.6.6 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2183
* Bump platformdirs from 4.3.8 to 4.4.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2184
* Make web interface accessible for Docker deployment by default by @soxoj in https://github.com/soxoj/maigret/pull/2189
* Bump coverage from 7.10.5 to 7.10.6 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2192
* Bump pytest-rerunfailures from 15.1 to 16.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2191
* Bump pytest-rerunfailures from 15.1 to 16.0.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2193
* Bump pytest from 8.4.1 to 8.4.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2194
* Bump pytest-cov from 6.2.1 to 6.3.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2195
* Bump pytest-cov from 6.3.0 to 7.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2196
* Bump mypy from 1.17.1 to 1.18.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2197
* Bump black from 25.1.0 to 25.9.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2203
* Bump mypy from 1.18.1 to 1.18.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2202
* Bump pytest-asyncio from 1.1.0 to 1.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2200
* Bump pyinstaller from 6.15.0 to 6.16.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2199
* Bump reportlab from 4.4.3 to 4.4.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2206
* Bump coverage from 7.10.6 to 7.10.7 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2207
* Bump psutil from 7.0.0 to 7.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2201
* Bump asgiref from 3.9.1 to 3.9.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2204
* Bump lxml from 6.0.1 to 6.0.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2208
* Bump platformdirs from 4.4.0 to 4.5.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2223
* Bump asgiref from 3.9.2 to 3.10.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2220
* Bump yarl from 1.20.1 to 1.22.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2221
* Bump markupsafe from 3.0.2 to 3.0.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2209
* Bump multidict from 6.6.4 to 6.7.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2224
* Bump idna from 3.10 to 3.11 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2227
* Bump aiohttp from 3.12.15 to 3.13.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2225
* Bump coverage from 7.10.7 to 7.11.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2230
* Bump certifi from 2025.8.3 to 2025.10.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2228
* Bump pytest-rerunfailures from 16.0.1 to 16.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2229
* Bump attrs from 25.3.0 to 25.4.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2226
* Bump aiohttp from 3.13.0 to 3.13.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2237
* Bump pypdf from 6.0.0 to 6.1.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2233
* Bump black from 25.9.0 to 25.11.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2239
* Bump python-bidi from 0.6.6 to 0.6.7 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2234
* Bump psutil from 7.1.0 to 7.1.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2240
* Bump coverage from 7.11.0 to 7.12.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2241
* Bump werkzeug from 3.1.3 to 3.1.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2248
* Bump pypdf from 6.1.3 to 6.4.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2245
* Bump asgiref from 3.10.0 to 3.11.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2243
* Bump pytest-asyncio from 1.2.0 to 1.3.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2242
* Bump aiohttp from 3.13.2 to 3.13.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2261
* Bump pytest from 8.4.2 to 9.0.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2244
* Bump mypy from 1.18.2 to 1.19.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2250
* ♻️ Refactor: Hardcoded relative path for database file by @tang-vu in https://github.com/soxoj/maigret/pull/2285
* ✨ Quality: Missing tests for settings cascade and override logic by @tang-vu in https://github.com/soxoj/maigret/pull/2287
* ✨ Quality: Unexpanded tilde in file path by @tang-vu in https://github.com/soxoj/maigret/pull/2283
* Bump urllib3 from 2.5.0 to 2.6.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2262
* Bump pillow from 11.0.0 to 12.1.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2271
* Bump black from 25.11.0 to 26.3.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2280
* Bump cryptography from 44.0.1 to 46.0.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2270
* Bump pypdf from 6.4.0 to 6.9.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2281
* Dockerfile fix by @soxoj in https://github.com/soxoj/maigret/pull/2290
* Fixed false positives in top-500 by @soxoj in https://github.com/soxoj/maigret/pull/2292
* Update Telegram bot link in README by @soxoj in https://github.com/soxoj/maigret/pull/2293
* Pyinstaller GitHub workflow fix by @soxoj in https://github.com/soxoj/maigret/pull/2298
* Twitter fixed, mirrors mechanism improvement by @soxoj in https://github.com/soxoj/maigret/pull/2299
* build(deps): bump flask from 3.1.2 to 3.1.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2289
* Bump reportlab from 4.4.4 to 4.4.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2251
* build(deps): bump werkzeug from 3.1.4 to 3.1.6 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2288
* Bump certifi from 2025.10.5 to 2025.11.12 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2249
* Update Telegram bot link in README by @soxoj in https://github.com/soxoj/maigret/pull/2300
* Improve site-check quality by @soxoj in https://github.com/soxoj/maigret/pull/2301
* feat(sites): fix false positives: disable 74 broken sites, fix 8 with… by @soxoj in https://github.com/soxoj/maigret/pull/2302
* Update sites list workflow by @soxoj in https://github.com/soxoj/maigret/pull/2303
* Bump svglib from 1.5.1 to 1.6.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2205
* feat(workflow): fix update site data workflow dependency by @soxoj in https://github.com/soxoj/maigret/pull/2306
* Re-enable taplink.cc with browser User-Agent to bypass Cloudflare by @Copilot in https://github.com/soxoj/maigret/pull/2308
* feat(workflow): fix update site data workflow err by @soxoj in https://github.com/soxoj/maigret/pull/2312
* Update site data workflow fix: remove ambiguous main tag by @soxoj in https://github.com/soxoj/maigret/pull/2313
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2314
* Fix Love.Mail.ru: update to numeric-only identifiers and new profile URL by @Copilot in https://github.com/soxoj/maigret/pull/2307
* Remove dead site xxxforum.org by @Copilot in https://github.com/soxoj/maigret/pull/2310
* Disable forums.developer.nvidia.com (auth-gated user profiles) by @Copilot in https://github.com/soxoj/maigret/pull/2305
* Pin requests-toolbelt>=1.0.0 to fix urllib3 v2 incompatibility by @Copilot in https://github.com/soxoj/maigret/pull/2316
* build(deps): bump reportlab from 4.4.5 to 4.4.10 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2323
* build(deps-dev): bump coverage from 7.12.0 to 7.13.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2321
* build(deps-dev): bump pytest-cov from 7.0.0 to 7.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2320
* build(deps): bump aiohttp-socks from 0.10.1 to 0.11.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2319
* Disable false-positive site probe: amateurvoyeurforum.com by @Copilot in https://github.com/soxoj/maigret/pull/2332
* Disable forums.stevehoffman.tv due to false positives by @Copilot in https://github.com/soxoj/maigret/pull/2331
* [WIP] Fix false-positive probe for vegalab site by @Copilot in https://github.com/soxoj/maigret/pull/2336
* Fix RoyalCams site check using BongaCams white-label pattern by @Copilot in https://github.com/soxoj/maigret/pull/2334
* Fix Setlist site check: switch to message checkType with proper markers by @Copilot in https://github.com/soxoj/maigret/pull/2333
* [WIP] Fix invalid link on forums.imore.com by @Copilot in https://github.com/soxoj/maigret/pull/2337
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2315
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2339
* Fix false-positive site probe: Re-enable Taplink with message checkType by @Copilot in https://github.com/soxoj/maigret/pull/2326
* build(deps): bump aiodns from 3.5.0 to 4.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2345
* build(deps-dev): bump mypy from 1.19.0 to 1.19.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2347
* Disable Librusec site check (false positive) by @Copilot in https://github.com/soxoj/maigret/pull/2349
* Disable MirTesen site check (false positive) by @Copilot in https://github.com/soxoj/maigret/pull/2350
* build(deps): bump attrs from 25.4.0 to 26.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2344
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2341
* feat: add cybersecurity platforms + re-enable Root-Me by @juliosuas in https://github.com/soxoj/maigret/pull/2318
* Fix club.cnews.ru false positive: switch from status_code to message checkType by @Copilot in https://github.com/soxoj/maigret/pull/2342
* Fix SoundCloud false-positive: switch to message-based check by @Copilot in https://github.com/soxoj/maigret/pull/2355
* build(deps): bump certifi from 2025.11.12 to 2026.2.25 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2346
* feat: add tag blacklisting via `--exclude-tags` by @Copilot in https://github.com/soxoj/maigret/pull/2352
* Fix domain substring matching and NoneType crash in submit dialog by @Copilot in https://github.com/soxoj/maigret/pull/2367
* feat(core): add POST request support, new sites, migrate to Majestic Million ranking by @soxoj in https://github.com/soxoj/maigret/pull/2317
* Fix update-site-data workflow race condition on branch push by @Copilot in https://github.com/soxoj/maigret/pull/2366
* Fix false-positive site checks reported by Maigret Bot by @soxoj in https://github.com/soxoj/maigret/pull/2376
* build(deps): bump pycountry from 24.6.1 to 26.2.16 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2382
* Added Max.ru check; --no-progressbar flag fixed by @soxoj in https://github.com/soxoj/maigret/pull/2386
* build(deps): bump asgiref from 3.11.0 to 3.11.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2384
* build(deps): bump yarl from 1.22.0 to 1.23.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2383
* build(deps): bump pypdf from 6.9.1 to 6.9.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2392
* build(deps-dev): bump pytest-httpserver from 1.1.0 to 1.1.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2397
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2399
* build(deps): bump requests from 2.32.5 to 2.33.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2394
* Readme update: commercial use by @soxoj in https://github.com/soxoj/maigret/pull/2403
* build(deps): bump pyinstaller from 6.16.0 to 6.19.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2405
* build(deps): bump psutil from 7.1.3 to 7.2.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2406
* build(deps-dev): bump pytest from 9.0.1 to 9.0.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2381
* build(deps): bump soupsieve from 2.8 to 2.8.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2404
* Sites re-check by @soxoj in https://github.com/soxoj/maigret/pull/2423
* Add urlProbes by @soxoj in https://github.com/soxoj/maigret/pull/2425
* build(deps): bump cryptography from 46.0.5 to 46.0.6 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2422
* Tags and site names improvements by @soxoj in https://github.com/soxoj/maigret/pull/2427
* Overhaul site tags and naming: add social tag to 33 networks, fill mi… by @soxoj in https://github.com/soxoj/maigret/pull/2430
* build(deps): bump multidict from 6.7.0 to 6.7.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2396
* build(deps): bump chardet from 5.2.0 to 7.4.0.post2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2436
* build(deps): bump platformdirs from 4.5.0 to 4.9.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2434
* build(deps): bump aiohttp from 3.13.3 to 3.13.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2435
* build(deps): bump pygments from 2.18.0 to 2.20.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2440
* build(deps): bump requests from 2.33.0 to 2.33.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2444
* build(deps-dev): bump mypy from 1.19.1 to 1.20.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2447
* build(deps): bump aiohttp from 3.13.4 to 3.13.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2448
* Add site protection tracking system, fix broken site checks (Instagra… by @soxoj in https://github.com/soxoj/maigret/pull/2452
* Multiple lint and types fixes by @soxoj in https://github.com/soxoj/maigret/pull/2454
* fix(data): update InterPals absence string to match current site response by @juliosuas in https://github.com/soxoj/maigret/pull/2442
* Update of MIT License by @soxoj in https://github.com/soxoj/maigret/pull/2455
* Added Crypto/Web3 site checks by @soxoj in https://github.com/soxoj/maigret/pull/2457
* DB update mechanism by @soxoj in https://github.com/soxoj/maigret/pull/2458
* Fix false positives by @soxoj in https://github.com/soxoj/maigret/pull/2459
* False positive fixes by @soxoj in https://github.com/soxoj/maigret/pull/2460
* build(deps): bump curl-cffi from 0.14.0 to 0.15.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2462
* Add Markdown reports for LLM analysis by @soxoj in https://github.com/soxoj/maigret/pull/2463
* Sites fixes by @soxoj in https://github.com/soxoj/maigret/pull/2464
* Add installation troubleshooting for missing system dependencies by @Copilot in https://github.com/soxoj/maigret/pull/2465
* Fix Spotify, add Spotify Community forum by @soxoj in https://github.com/soxoj/maigret/pull/2467
* Fix crash on `-a --self-check` by adding exception handling to site check coroutines by @Copilot in https://github.com/soxoj/maigret/pull/2466
* Fix failing test for custom DB path resolution by @soxoj in https://github.com/soxoj/maigret/pull/2468
* Bump lxml minimum to 6.0.2 for Python 3.14 compatibility by @ocervell in https://github.com/soxoj/maigret/pull/2279
* build(deps-dev): bump pytest from 9.0.2 to 9.0.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2473
* Update HackTheBox and Wikipedia to use new API endpoints by @Copilot in https://github.com/soxoj/maigret/pull/2470
* Automated Sites List Update by @github-actions[bot] in https://github.com/soxoj/maigret/pull/2474
* build(deps): bump chardet from 7.4.0.post2 to 7.4.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2472
* build(deps): bump cryptography from 46.0.6 to 46.0.7 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2475
* vBulletin cleanup, Flarum sites, engine stats, UA bump by @soxoj in https://github.com/soxoj/maigret/pull/2476
* build(deps): bump platformdirs from 4.9.4 to 4.9.6 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2477
* Re-enable 69 stale-disabled sites validated via self-check by @soxoj in https://github.com/soxoj/maigret/pull/2478
* Fix false positives by @soxoj in https://github.com/soxoj/maigret/pull/2499
* build(deps): bump socid-extractor from 0.0.27 to 0.0.28 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2502
* build(deps): bump lxml from 6.0.2 to 6.0.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2501
* Disable Kinja.com site check by @Copilot in https://github.com/soxoj/maigret/pull/2503
* Added 3 sites, fixed 6, disabled 8 by @soxoj in https://github.com/soxoj/maigret/pull/2505
* Bump to 0.6.0 by @soxoj in https://github.com/soxoj/maigret/pull/2506
* Update workflow to trigger on published releases by @soxoj in https://github.com/soxoj/maigret/pull/2508

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.5.0...v0.6.0

## [0.5.0] - 2025-08-10
* Site Supression by @C3n7ral051nt4g3ncy in https://github.com/soxoj/maigret/pull/627
* Bump yarl from 1.7.2 to 1.8.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/626
* Streaming sites by @soxoj in https://github.com/soxoj/maigret/pull/628
* Mirrors by @fen0s in https://github.com/soxoj/maigret/pull/630
* Added Instagram scrapers by @soxoj in https://github.com/soxoj/maigret/pull/633
* Bump psutil from 5.9.1 to 5.9.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/624
* Bump pypdf2 from 2.10.4 to 2.10.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/625
* Invalid results fixes by @soxoj in https://github.com/soxoj/maigret/pull/634
* Bump pytest-httpserver from 1.0.5 to 1.0.6 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/638
* Bump pypdf2 from 2.10.5 to 2.10.8 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/641
* Bump certifi from 2022.6.15 to 2022.9.14 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/644
* Bump idna from 3.3 to 3.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/640
* fix false positives from bot by @fen0s in https://github.com/soxoj/maigret/pull/663
* Add pre commit hook by @fen0s in https://github.com/soxoj/maigret/pull/664
* site deletion by @C3n7ral051nt4g3ncy in https://github.com/soxoj/maigret/pull/648
* Changed docker run to interactive and remove on exit by @dr-BEat in https://github.com/soxoj/maigret/pull/675
* Corrected grammar in README.md by @Trkzi-Omar in https://github.com/soxoj/maigret/pull/674
* fix sites from issues by @fen0s in https://github.com/soxoj/maigret/pull/680
* correct username in usage examples by @LeonGr in https://github.com/soxoj/maigret/pull/673
* Update README.md by @johanburati in https://github.com/soxoj/maigret/pull/669
* Fix typos by @LorenzoSapora in https://github.com/soxoj/maigret/pull/681
* Build docker images for arm64 and amd64 by @krydos in https://github.com/soxoj/maigret/pull/687
* Bump certifi from 2022.9.14 to 2022.9.24 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/652
* Bump aiohttp from 3.8.1 to 3.8.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/651
* Bump arabic-reshaper from 2.1.3 to 2.1.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/650
* Update README.md, Repl.it -> Replit with new badge by @PeterDaveHello in https://github.com/soxoj/maigret/pull/692
* Refactor Dockerfile with best practices by @PeterDaveHello in https://github.com/soxoj/maigret/pull/691
* Improve README.md Installation section by @PeterDaveHello in https://github.com/soxoj/maigret/pull/690
* Bump pytest-cov from 3.0.0 to 4.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/688
* Bump stem from 1.8.0 to 1.8.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/689
* Bump typing-extensions from 4.3.0 to 4.4.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/698
* Typo fixes in error.py by @Ben-Chapman in https://github.com/soxoj/maigret/pull/711
* Fixed docs about tags by @soxoj in https://github.com/soxoj/maigret/pull/715
* Fixed lightstalking.com by @soxoj in https://github.com/soxoj/maigret/pull/716
* Fixed YouTube by @soxoj in https://github.com/soxoj/maigret/pull/717
* Bump pytest-asyncio from 0.19.0 to 0.20.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/732
* Updated snapcraft yaml by @kz6fittycent in https://github.com/soxoj/maigret/pull/720
* Bump colorama from 0.4.5 to 0.4.6 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/733
* Bump pytest from 7.1.3 to 7.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/734
* disable not working sites by @fen0s in https://github.com/soxoj/maigret/pull/739
* disable broken sites by @fen0s in https://github.com/soxoj/maigret/pull/756
* Bump cloudscraper from 1.2.64 to 1.2.66 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/769
* fix opensea and shutterstock, disable a few dead sites by @fen0s in https://github.com/soxoj/maigret/pull/798
* Fixed documentation URL by @soxoj in https://github.com/soxoj/maigret/pull/799
* Small readme fix by @soxoj in https://github.com/soxoj/maigret/pull/857
* docs spelling error by @Nadeem-05 in https://github.com/soxoj/maigret/pull/866
* Fix Pinterest false positive by @therealchiendat in https://github.com/soxoj/maigret/pull/862
* Added new Websites by @codyMar30 in https://github.com/soxoj/maigret/pull/838
* Update "future" package to v0.18.3 by @PeterDaveHello in https://github.com/soxoj/maigret/pull/834
* Bump certifi from 2022.9.24 to 2022.12.7 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/793
* Update dependency - networkx from v2.5.1 to v2.6 by @PeterDaveHello in https://github.com/soxoj/maigret/pull/738
* Bump reportlab from 3.6.11 to 3.6.12 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/735
* Bump typing-extensions from 4.4.0 to 4.5.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/888
* Bump psutil from 5.9.2 to 5.9.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/741
* Bump attrs from 22.1.0 to 22.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/892
* Bump multidict from 6.0.2 to 6.0.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/891
* Fixed false positives, updated networkx dep, some lint fixes by @soxoj in https://github.com/soxoj/maigret/pull/894
* Bump lxml from 4.9.1 to 4.9.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/900
* Bump yarl from 1.8.1 to 1.8.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/899
* Fixed false positives on Mastodon sites by @soxoj in https://github.com/soxoj/maigret/pull/901
* Added valid regex for Mastodon instances (#848) by @soxoj in https://github.com/soxoj/maigret/pull/906
* Fix missing Mastodon Regex on #906 by @therealchiendat in https://github.com/soxoj/maigret/pull/908
* Bump tqdm from 4.64.1 to 4.65.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/905
* Bump requests from 2.28.1 to 2.28.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/904
* Bump psutil from 5.9.4 to 5.9.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/910
* fix deployment of tests by @noraj in https://github.com/soxoj/maigret/pull/933
* Added 26 ENS and similar domains with tag `crypto` by @soxoj in https://github.com/soxoj/maigret/pull/942
* Bump requests from 2.28.2 to 2.31.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/957
* Update wizard.py by @engNoori in https://github.com/soxoj/maigret/pull/1016
* Improved search through UnstoppableDomains by @soxoj in https://github.com/soxoj/maigret/pull/1040
* Added memory.lol (Twitter usernames archive) by @soxoj in https://github.com/soxoj/maigret/pull/1067
* Disabled and fixed several sites by @soxoj in https://github.com/soxoj/maigret/pull/1132
* Fixed some sites (again) by @soxoj in https://github.com/soxoj/maigret/pull/1133
* fix(sec): upgrade reportlab to 3.6.13 by @realize096 in https://github.com/soxoj/maigret/pull/1051
* Add compatibility with pytest >= 7.3.0 by @tjni in https://github.com/soxoj/maigret/pull/1117
* Additionally fixed sites, win32 build fix by @soxoj in https://github.com/soxoj/maigret/pull/1148
* Sites fixes 250823 by @soxoj in https://github.com/soxoj/maigret/pull/1149
* Bump reportlab from 3.6.12 to 4.0.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1160
* Bump certifi from 2022.12.7 to 2023.7.22 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1070
* fix(sec): upgrade certifi to 2022.12.07 by @realize096 in https://github.com/soxoj/maigret/pull/1173
* Bump cloudscraper from 1.2.66 to 1.2.71 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/914
* Some sites fixed & cloudflare detection by @soxoj in https://github.com/soxoj/maigret/pull/1178
* EasyInstaller because everyone likes saving time :) by @CatchySmile in https://github.com/soxoj/maigret/pull/1212
* Tests fixes + last updates by @soxoj in https://github.com/soxoj/maigret/pull/1228
* Bump pypdf2 from 2.10.8 to 3.0.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/815
* Bump pyvis from 0.2.1 to 0.3.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/861
* Bump xhtml2pdf from 0.2.8 to 0.2.11 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/935
* Bump flake8 from 5.0.4 to 6.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1091
* Bump aiohttp from 3.8.3 to 3.8.6 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1222
* Specified pyinstaller version by @soxoj in https://github.com/soxoj/maigret/pull/1230
* Pyinstaller fix by @soxoj in https://github.com/soxoj/maigret/pull/1231
* Test pyinstaller on dev branch by @soxoj in https://github.com/soxoj/maigret/pull/1233
* Update main from dev again by @soxoj in https://github.com/soxoj/maigret/pull/1234
* Bump typing-extensions from 4.5.0 to 4.8.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1239
* Bump pytest-rerunfailures from 10.2 to 12.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1237
* Bump async-timeout from 4.0.2 to 4.0.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1238
* Changed pyinstaller dir by @soxoj in https://github.com/soxoj/maigret/pull/1245
* Bump tqdm from 4.65.0 to 4.66.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1235
* Updating site checkers, disabling suspended sites by @MeowyPouncer in https://github.com/soxoj/maigret/pull/1266
* Updated site statistics by @soxoj in https://github.com/soxoj/maigret/pull/1273
* Compat RegataOS (Opensuse) by @Jeiel0rbit in https://github.com/soxoj/maigret/pull/1308
* fix reddit by @hhhtylerw in https://github.com/soxoj/maigret/pull/1296
* Added Telegram bot link by @soxoj in https://github.com/soxoj/maigret/pull/1321
* Added SOWEL classification by @soxoj in https://github.com/soxoj/maigret/pull/1453
* Bump jinja2 from 3.1.2 to 3.1.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1358
* Fixed/Disabled sites. Update requirements.txt by @rly0nheart in https://github.com/soxoj/maigret/pull/1517
* Fixed 4 sites, added 6 sites, disabled 27 sites by @rly0nheart in https://github.com/soxoj/maigret/pull/1536
* Fixed 3 sites, disabed 3, added  by @rly0nheart in https://github.com/soxoj/maigret/pull/1539
* Bump socid-extractor from 0.0.24 to 0.0.26 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1546
* Added code conventions to CONTRIBUTING.md by @Lord-Topa in https://github.com/soxoj/maigret/pull/1589
* Readme by @Lord-Topa in https://github.com/soxoj/maigret/pull/1588
* Update data.json by @ranlo in https://github.com/soxoj/maigret/pull/1559
* Adding permutator feature for usernames by @balestek in https://github.com/soxoj/maigret/pull/1575
* Alik.cz indirectly requests removal by @ppfeister in https://github.com/soxoj/maigret/pull/1671
* Fixed 1 site, PyInstaller workflow, Google Colab example by @Ixve in https://github.com/soxoj/maigret/pull/1558
* Bump soupsieve from 2.5 to 2.6 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1708
* Added dev documentation, fixed some sites, removed GitHub issue links… by @soxoj in https://github.com/soxoj/maigret/pull/1869
* Bump cryptography from 42.0.7 to 43.0.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1870
* Bump requests-futures from 1.0.1 to 1.0.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1868
* Bump werkzeug from 3.0.3 to 3.0.6 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1846
* Added .readthedocs.yaml, fixed Pyinstaller and Docker workflows by @soxoj in https://github.com/soxoj/maigret/pull/1874
* Added GitHub and BuyMeACoffee sponsorships by @soxoj in https://github.com/soxoj/maigret/pull/1875
* Bump psutil from 5.9.5 to 6.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1839
* Bump flake8 from 6.1.0 to 7.1.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1692
* Bump future from 0.18.3 to 1.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1545
* Bump urllib3 from 2.2.1 to 2.2.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1600
* Bump certifi from 2023.11.17 to 2024.8.30 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1840
* Fixed test for aiohttp 3.10 by @soxoj in https://github.com/soxoj/maigret/pull/1876
* Bump aiohttp from 3.9.5 to 3.10.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1721
* Added new badges to README by @soxoj in https://github.com/soxoj/maigret/pull/1877
* Show detailed error statistics for `-v` by @soxoj in https://github.com/soxoj/maigret/pull/1879
* Disabled unavailable sites by @soxoj in https://github.com/soxoj/maigret/pull/1880
* Added 7 sites, implemented integration with Marple, docs update by @soxoj in https://github.com/soxoj/maigret/pull/1881
* Bump pefile from 2022.5.30 to 2024.8.26 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1883
* Bump lxml from 4.9.4 to 5.3.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1884
* New sites added by @soxoj in https://github.com/soxoj/maigret/pull/1888
* Improved self-check mode, added 15 sites by @soxoj in https://github.com/soxoj/maigret/pull/1887
* Bump pyinstaller from 6.1 to 6.11.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1882
* Bump pytest-asyncio from 0.23.7 to 0.23.8 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1885
* Pyinstaller bump & pefile fix by @soxoj in https://github.com/soxoj/maigret/pull/1890
* Bump python-bidi from 0.4.2 to 0.6.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1886
* Sites checks fixes by @soxoj in https://github.com/soxoj/maigret/pull/1896
* Parallel execution optimization by @soxoj in https://github.com/soxoj/maigret/pull/1897
* Maigret bot support (custom progress function fixed) by @soxoj in https://github.com/soxoj/maigret/pull/1898
* Bump markupsafe from 2.1.5 to 3.0.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1895
* Retries set to 0 by default, refactored code of executor with progress by @soxoj in https://github.com/soxoj/maigret/pull/1899
* Bump aiohttp-socks from 0.7.1 to 0.9.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1900
* Bump pycountry from 23.12.11 to 24.6.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1903
* Bump pytest-cov from 4.1.0 to 6.0.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1902
* Bump pyvis from 0.2.1 to 0.3.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1893
* Close http connections (#1595) by @soxoj in https://github.com/soxoj/maigret/pull/1905
* New logo by @soxoj in https://github.com/soxoj/maigret/pull/1906
* Fixed dateutil parsing error for CDT timezone by @soxoj in https://github.com/soxoj/maigret/pull/1907
* Bump alive-progress from 2.4.1 to 3.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1910
* Permutator output and documentation updates by @soxoj in https://github.com/soxoj/maigret/pull/1914
* Bump aiohttp from 3.11.7 to 3.11.8 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1912
* Bump async-timeout from 4.0.3 to 5.0.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1909
* An recursive search animation in README has been updated by @soxoj in https://github.com/soxoj/maigret/pull/1915
* Bump pytest-rerunfailures from 12.0 to 15.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1911
* Bump attrs from 22.2.0 to 24.2.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1913
* Sites fixes by @soxoj in https://github.com/soxoj/maigret/pull/1917
* Update README.md by @soxoj in https://github.com/soxoj/maigret/pull/1919
* Refactored sites module, updated documentation by @soxoj in https://github.com/soxoj/maigret/pull/1918
* Bump aiohttp from 3.11.8 to 3.11.9 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1920
* Bump pytest from 7.4.4 to 8.3.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1923
* Bump yarl from 1.18.0 to 1.18.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1922
* Bump pytest-asyncio from 0.23.8 to 0.24.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1925
* Documentation update by @soxoj in https://github.com/soxoj/maigret/pull/1926
* Bump mock from 4.0.3 to 5.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1921
* Bump pywin32-ctypes from 0.2.1 to 0.2.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1924
* Installation docs update by @soxoj in https://github.com/soxoj/maigret/pull/1927
* Disabled Figma check by @soxoj in https://github.com/soxoj/maigret/pull/1928
* Put Windows executable in Releases for each dev and main commit by @soxoj in https://github.com/soxoj/maigret/pull/1929
* Updated PyInstaller workflow by @soxoj in https://github.com/soxoj/maigret/pull/1930
* Documentation update by @soxoj in https://github.com/soxoj/maigret/pull/1931
* Fixed Figma check and some bugs by @soxoj in https://github.com/soxoj/maigret/pull/1932
* Bump six from 1.16.0 to 1.17.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1933
* Activation mechanism documentation added by @soxoj in https://github.com/soxoj/maigret/pull/1935
* Readme/docs update based on GH discussions by @soxoj in https://github.com/soxoj/maigret/pull/1936
* Bump aiohttp from 3.11.9 to 3.11.10 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1937
* Weibo site check fix, activation mechanism added by @soxoj in https://github.com/soxoj/maigret/pull/1938
* Fixed Ebay and BongaCams checks by @soxoj in https://github.com/soxoj/maigret/pull/1939
* Sites fixes by @soxoj in https://github.com/soxoj/maigret/pull/1940
* Fixed Linktr and discourse.mozilla.org by @soxoj in https://github.com/soxoj/maigret/pull/1941
* Refactored self-check method, code formatting, small lint fixes by @soxoj in https://github.com/soxoj/maigret/pull/1942
* Refactoring, test coverage increased to 60% by @soxoj in https://github.com/soxoj/maigret/pull/1943
* Added a test for submitter by @soxoj in https://github.com/soxoj/maigret/pull/1944
* Update README.md by @soxoj in https://github.com/soxoj/maigret/pull/1949
* Updated OP.GG checks by @soxoj in https://github.com/soxoj/maigret/pull/1950
* Fixed ProductHunt check by @soxoj in https://github.com/soxoj/maigret/pull/1951
* Improved check feature extraction function, added tests by @soxoj in https://github.com/soxoj/maigret/pull/1952
* Submit improvements and site check fixes by @soxoj in https://github.com/soxoj/maigret/pull/1956
* chore: update submit.py by @eltociear in https://github.com/soxoj/maigret/pull/1957
* Fixed Gravatar parsing (socid_extractor) by @soxoj in https://github.com/soxoj/maigret/pull/1958
* Site check fixes by @soxoj in https://github.com/soxoj/maigret/pull/1962
* fix bad linux filename generation by @overcuriousity in https://github.com/soxoj/maigret/pull/1961
* Bump pytest-asyncio from 0.24.0 to 0.25.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1963
* Fixed flaky tests to check cookies by @soxoj in https://github.com/soxoj/maigret/pull/1965
* Preparation of 0.5.0 alpha version by @soxoj in https://github.com/soxoj/maigret/pull/1966
* Created web frontend launched via --web flag by @overcuriousity in https://github.com/soxoj/maigret/pull/1967
* Bump certifi from 2024.8.30 to 2024.12.14 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1969
* Bump attrs from 24.2.0 to 24.3.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1970
* Added web interface docs by @soxoj in https://github.com/soxoj/maigret/pull/1972
* Small docs and parameters fixes for web interface mode by @soxoj in https://github.com/soxoj/maigret/pull/1973
* [ImgBot] Optimize images by @imgbot[bot] in https://github.com/soxoj/maigret/pull/1974
* Improving the web interface by @overcuriousity in https://github.com/soxoj/maigret/pull/1975
* make graph more meaningful by @overcuriousity in https://github.com/soxoj/maigret/pull/1977
* Async generator-executor for site checks by @soxoj in https://github.com/soxoj/maigret/pull/1978
* Bump aiohttp from 3.11.10 to 3.11.11 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1979
* Bump psutil from 6.1.0 to 6.1.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1980
* Bump aiohttp-socks from 0.9.1 to 0.10.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1985
* Bump mypy from 1.13.0 to 1.14.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1983
* Bump aiohttp-socks from 0.10.0 to 0.10.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1987
* Bump jinja2 from 3.1.4 to 3.1.5 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1982
* Bump coverage from 7.6.9 to 7.6.10 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1986
* Bump pytest-asyncio from 0.25.0 to 0.25.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1989
* Bump mypy from 1.14.0 to 1.14.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1988
* Bump pytest-asyncio from 0.25.1 to 0.25.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/1990
* docs: update usage-examples.rst by @eltociear in https://github.com/soxoj/maigret/pull/1996
* upload-artifact action in python test workflow updated to v4 by @soxoj in https://github.com/soxoj/maigret/pull/2024
* Pass db_file configuration to web interface by @pykereaper in https://github.com/soxoj/maigret/pull/2019
* Fix usage of data.json files from web by @pykereaper in https://github.com/soxoj/maigret/pull/2020
* Bump black from 24.10.0 to 25.1.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2001
* Important Update Installer.bat by @CatchySmile in https://github.com/soxoj/maigret/pull/1994
* Bump cryptography from 44.0.0 to 44.0.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2005
* Bump jinja2 from 3.1.5 to 3.1.6 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2011
* [#2010] Add 6 more websites to manage by @pylapp in https://github.com/soxoj/maigret/pull/2009
* Bump flask from 3.1.0 to 3.1.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2028
* Bump requests from 2.32.3 to 2.32.4 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2026
* Bump pycares from 4.5.0 to 4.9.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2025
* Bump pytest-asyncio from 0.25.2 to 0.26.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2016
* Bump urllib3 from 2.2.3 to 2.5.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2027
* Disable ICQ site by @Echo-Darlyson in https://github.com/soxoj/maigret/pull/1993
* Bump attrs from 24.3.0 to 25.3.0 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2014
* Bump certifi from 2024.12.14 to 2025.1.31 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2004
* Bump typing-extensions from 4.12.2 to 4.14.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2038
* Disable AskFM by @MR-VL in https://github.com/soxoj/maigret/pull/2037
* Bump platformdirs from 4.3.6 to 4.3.8 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2033
* Bump coverage from 7.6.10 to 7.9.2 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2039
* Bump aiohttp from 3.11.11 to 3.12.14 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2041
* Bump yarl from 1.18.3 to 1.20.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2032
* Fixed test dialog_adds_site_negative by @soxoj in https://github.com/soxoj/maigret/pull/2107
* Bump reportlab from 4.2.5 to 4.4.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2063
* Bump asgiref from 3.8.1 to 3.9.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2040
* Bump multidict from 6.1.0 to 6.6.3 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2034
* Bump pytest-rerunfailures from 15.0 to 15.1 by @dependabot[bot] in https://github.com/soxoj/maigret/pull/2030

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.4.4...v0.5.0

## [0.4.4] - 2022-09-03
* Fixed some false positives by @soxoj in https://github.com/soxoj/maigret/pull/433
* Drop Python 3.6 support by @soxoj in https://github.com/soxoj/maigret/pull/434
* Bump xhtml2pdf from 0.2.5 to 0.2.7 by @dependabot in https://github.com/soxoj/maigret/pull/409
* Bump reportlab from 3.6.6 to 3.6.9 by @dependabot in https://github.com/soxoj/maigret/pull/403
* Bump markupsafe from 2.0.1 to 2.1.1 by @dependabot in https://github.com/soxoj/maigret/pull/389
* Bump pycountry from 22.1.10 to 22.3.5 by @dependabot in https://github.com/soxoj/maigret/pull/384
* Bump pypdf2 from 1.26.0 to 1.27.4 by @dependabot in https://github.com/soxoj/maigret/pull/438
* Update GH actions by @soxoj in https://github.com/soxoj/maigret/pull/439
* Bump tqdm from 4.63.0 to 4.64.0 by @dependabot in https://github.com/soxoj/maigret/pull/440
* Bump jinja2 from 3.0.3 to 3.1.1 by @dependabot in https://github.com/soxoj/maigret/pull/441
* Bump soupsieve from 2.3.1 to 2.3.2 by @dependabot in https://github.com/soxoj/maigret/pull/436
* Bump pypdf2 from 1.26.0 to 1.27.4 by @dependabot in https://github.com/soxoj/maigret/pull/442
* Bump pyvis from 0.1.9 to 0.2.0 by @dependabot in https://github.com/soxoj/maigret/pull/443
* Bump pypdf2 from 1.27.4 to 1.27.6 by @dependabot in https://github.com/soxoj/maigret/pull/448
* Bump typing-extensions from 4.1.1 to 4.2.0 by @dependabot in https://github.com/soxoj/maigret/pull/447
* Bump soupsieve from 2.3.2 to 2.3.2.post1 by @dependabot in https://github.com/soxoj/maigret/pull/444
* Bump pypdf2 from 1.27.6 to 1.27.7 by @dependabot in https://github.com/soxoj/maigret/pull/449
* Bump pypdf2 from 1.27.7 to 1.27.8 by @dependabot in https://github.com/soxoj/maigret/pull/450
* XMind 8 report warning and some docs update by @soxoj in https://github.com/soxoj/maigret/pull/452
* False positive fixes 24.04.22 by @soxoj in https://github.com/soxoj/maigret/pull/455
* Bump pypdf2 from 1.27.8 to 1.27.9 by @dependabot in https://github.com/soxoj/maigret/pull/456
* Bump pytest from 7.0.1 to 7.1.2 by @dependabot in https://github.com/soxoj/maigret/pull/457
* Bump jinja2 from 3.1.1 to 3.1.2 by @dependabot in https://github.com/soxoj/maigret/pull/460
* Ubisoft forums addition by @fen0s in https://github.com/soxoj/maigret/pull/461
* Add BYOND, Figma, BeatStars by @fen0s in https://github.com/soxoj/maigret/pull/462
* fix Figma username definition, add a bunch of sites by @fen0s in https://github.com/soxoj/maigret/pull/464
* Bump pypdf2 from 1.27.9 to 1.27.10 by @dependabot in https://github.com/soxoj/maigret/pull/465
* Bump pypdf2 from 1.27.10 to 1.27.12 by @dependabot in https://github.com/soxoj/maigret/pull/466
* Sites fixes 05 05 22 by @soxoj in https://github.com/soxoj/maigret/pull/469
* Bump pyvis from 0.2.0 to 0.2.1 by @dependabot in https://github.com/soxoj/maigret/pull/472
* Social analyzer websites, also fixing presense strs by @fen0s in https://github.com/soxoj/maigret/pull/471
* Updated logic of false positive risk estimating by @soxoj in https://github.com/soxoj/maigret/pull/475
* Improved usability of external progressbar func by @soxoj in https://github.com/soxoj/maigret/pull/476
* New sites added, some tags/rank update by @soxoj in https://github.com/soxoj/maigret/pull/477
* Added new sites by @soxoj in https://github.com/soxoj/maigret/pull/480
* Added new forums, updated ranks, some utils improvements by @soxoj in https://github.com/soxoj/maigret/pull/481
* Disabled sites with false positives results by @soxoj in https://github.com/soxoj/maigret/pull/482
* Bump certifi from 2021.10.8 to 2022.5.18.1 by @dependabot in https://github.com/soxoj/maigret/pull/488
* Bump psutil from 5.9.0 to 5.9.1 by @dependabot in https://github.com/soxoj/maigret/pull/490
* Bump pypdf2 from 1.27.12 to 1.28.1 by @dependabot in https://github.com/soxoj/maigret/pull/491
* Bump pypdf2 from 1.28.1 to 1.28.2 by @dependabot in https://github.com/soxoj/maigret/pull/493
* added and fixed some websites in data.json by @kustermariocoding in https://github.com/soxoj/maigret/pull/494
* Bump pypdf2 from 1.28.2 to 2.0.0 by @dependabot in https://github.com/soxoj/maigret/pull/504
* Bump pefile from 2021.9.3 to 2022.5.30 by @dependabot in https://github.com/soxoj/maigret/pull/499
* Updated sites list, added disabled Anilist by @soxoj in https://github.com/soxoj/maigret/pull/502
* Bump lxml from 4.8.0 to 4.9.0 by @dependabot in https://github.com/soxoj/maigret/pull/503
* Compatibility with Python 10 by @soxoj in https://github.com/soxoj/maigret/pull/509
* feat: add .log & .bak files to gitignore in https://github.com/soxoj/maigret/pull/511
* fix some sites and delete abandoned by @fen0s in https://github.com/soxoj/maigret/pull/526
* Fixesjulyfirst by @fen0s in https://github.com/soxoj/maigret/pull/533
* yazbel, aboutcar, zhihu by @fen0s in https://github.com/soxoj/maigret/pull/531
* Fixes july third by @fen0s in https://github.com/soxoj/maigret/pull/535
* Update data.json by @fen0s in https://github.com/soxoj/maigret/pull/539
* Update data.json by @fen0s in https://github.com/soxoj/maigret/pull/540
* Bump reportlab from 3.6.9 to 3.6.11 by @dependabot in https://github.com/soxoj/maigret/pull/543
* Bump requests from 2.27.1 to 2.28.1 by @dependabot in https://github.com/soxoj/maigret/pull/530
* Bump pypdf2 from 2.0.0 to 2.5.0 by @dependabot in https://github.com/soxoj/maigret/pull/542
* Bump xhtml2pdf from 0.2.7 to 0.2.8 by @dependabot in https://github.com/soxoj/maigret/pull/522
* Bump lxml from 4.9.0 to 4.9.1 by @dependabot in https://github.com/soxoj/maigret/pull/538
* disable yandex music + set utf8 encoding by @fen0s in https://github.com/soxoj/maigret/pull/562
* fix false positives by @fen0s in https://github.com/soxoj/maigret/pull/577
* disable Instagram, fix two false positives by @fen0s in https://github.com/soxoj/maigret/pull/578
* Bump certifi from 2022.5.18.1 to 2022.6.15 by @dependabot in https://github.com/soxoj/maigret/pull/551
* August15 by @fen0s in https://github.com/soxoj/maigret/pull/591
* Bump pytest-httpserver from 1.0.4 to 1.0.5 by @dependabot in https://github.com/soxoj/maigret/pull/583
* Bump typing-extensions from 4.2.0 to 4.3.0 by @dependabot in https://github.com/soxoj/maigret/pull/549
* Bump colorama from 0.4.4 to 0.4.5 by @dependabot in https://github.com/soxoj/maigret/pull/548
* Bump chardet from 4.0.0 to 5.0.0 by @dependabot in https://github.com/soxoj/maigret/pull/550
* Bump cloudscraper from 1.2.60 to 1.2.63 by @dependabot in https://github.com/soxoj/maigret/pull/600
* Bump flake8 from 4.0.1 to 5.0.4 by @dependabot in https://github.com/soxoj/maigret/pull/598
* Bump attrs from 21.4.0 to 22.1.0 by @dependabot in https://github.com/soxoj/maigret/pull/597
* Bump pytest-asyncio from 0.18.2 to 0.19.0 by @dependabot in https://github.com/soxoj/maigret/pull/601
* Bump pypdf2 from 2.5.0 to 2.10.4 by @dependabot in https://github.com/soxoj/maigret/pull/606
* Bump pytest from 7.1.2 to 7.1.3 by @dependabot in https://github.com/soxoj/maigret/pull/613
* Update sites.md -Gitmemory.com suppression by @C3n7ral051nt4g3ncy in https://github.com/soxoj/maigret/pull/610
* Bump cloudscraper from 1.2.63 to 1.2.64 by @dependabot in https://github.com/soxoj/maigret/pull/614
* Bump pycountry from 22.1.10 to 22.3.5 by @dependabot in https://github.com/soxoj/maigret/pull/607
* add ProtonMail, disable 3 broken sites by @fen0s in https://github.com/soxoj/maigret/pull/619
* Bump tqdm from 4.64.0 to 4.64.1 by @dependabot in https://github.com/soxoj/maigret/pull/618

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.4.3...v0.4.4

## [0.4.3] - 2022-04-13
* Added Sites to data.json by @kustermariocoding in https://github.com/soxoj/maigret/pull/386
* added new Websites to data.json by @kustermariocoding in https://github.com/soxoj/maigret/pull/390
* Skipped broken tests by @soxoj in https://github.com/soxoj/maigret/pull/397
* Added new Websites to data.json by @kustermariocoding in https://github.com/soxoj/maigret/pull/401
* Added new Websites to data.json by @kustermariocoding in https://github.com/soxoj/maigret/pull/404
* Updated statistics by @soxoj in https://github.com/soxoj/maigret/pull/406
* Added new Websites to data.json by @kustermariocoding in https://github.com/soxoj/maigret/pull/413
* Disabled houzz.com, updated sites statistics by @soxoj in https://github.com/soxoj/maigret/pull/422
* Fixed last false positives by @soxoj in https://github.com/soxoj/maigret/pull/424
* Fixed actual false positives by @soxoj in https://github.com/soxoj/maigret/pull/431

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.4.2...v0.4.3

## [0.4.2] - 2022-03-07
* [ImgBot] Optimize images by @imgbot in https://github.com/soxoj/maigret/pull/319
* Bump pytest-asyncio from 0.17.0 to 0.17.1 by @dependabot in https://github.com/soxoj/maigret/pull/321
* Bump pytest-asyncio from 0.17.1 to 0.17.2 by @dependabot in https://github.com/soxoj/maigret/pull/323
* Disabled Ruboard by @soxoj in https://github.com/soxoj/maigret/pull/327
* Disable kinooh, sites list update workflow added by @soxoj in https://github.com/soxoj/maigret/pull/329
* Bump multidict from 5.2.0 to 6.0.1 by @dependabot in https://github.com/soxoj/maigret/pull/332
* Bump multidict from 6.0.1 to 6.0.2 by @dependabot in https://github.com/soxoj/maigret/pull/333
* Bump pytest-httpserver from 1.0.3 to 1.0.4 by @dependabot in https://github.com/soxoj/maigret/pull/334
* Bump pytest from 6.2.5 to 7.0.0 by @dependabot in https://github.com/soxoj/maigret/pull/339
* Bump pytest-asyncio from 0.17.2 to 0.18.0 by @dependabot in https://github.com/soxoj/maigret/pull/340
* Bump pytest-asyncio from 0.18.0 to 0.18.1 by @dependabot in https://github.com/soxoj/maigret/pull/343
* Bump pytest from 7.0.0 to 7.0.1 by @dependabot in https://github.com/soxoj/maigret/pull/345
* Bump typing-extensions from 4.0.1 to 4.1.1 by @dependabot in https://github.com/soxoj/maigret/pull/346
* Bump lxml from 4.7.1 to 4.8.0 by @dependabot in https://github.com/soxoj/maigret/pull/350
* Pin reportlab version by @cyb3rk0tik in https://github.com/soxoj/maigret/pull/351
* Fix reportlab not only for testing by @cyb3rk0tik in https://github.com/soxoj/maigret/pull/352
* Added some scripts by @soxoj in https://github.com/soxoj/maigret/pull/355
* Added package publishing instruction by @soxoj in https://github.com/soxoj/maigret/pull/356
* Added DB statistics autoupdate and write to sites.md by @soxoj in https://github.com/soxoj/maigret/pull/357
* CI autoupdate by @soxoj in https://github.com/soxoj/maigret/pull/359
* Op.gg fixes by @soxoj in https://github.com/soxoj/maigret/pull/363
* Wikipedia fix by @soxoj in https://github.com/soxoj/maigret/pull/365
* Disabled Netvibes and LeetCode by @soxoj in https://github.com/soxoj/maigret/pull/366
* Fixed several false positives, improved statistics info by @soxoj in https://github.com/soxoj/maigret/pull/368
* Fix false positives  by @soxoj in https://github.com/soxoj/maigret/pull/370
* Fixed the rest of false positives for now by @soxoj in https://github.com/soxoj/maigret/pull/371
* Fix false positive and CI by @soxoj in https://github.com/soxoj/maigret/pull/372
* Added new sites to data.json by @kustermariocoding in https://github.com/soxoj/maigret/pull/375
* Fixed issue with str alexaRank by @soxoj in https://github.com/soxoj/maigret/pull/382
* Bump tqdm from 4.62.3 to 4.63.0 by @dependabot in https://github.com/soxoj/maigret/pull/374
* Bump pytest-asyncio from 0.18.1 to 0.18.2 by @dependabot in https://github.com/soxoj/maigret/pull/380
* @imgbot made their first contribution in https://github.com/soxoj/maigret/pull/319
* @kustermariocoding made their first contribution in https://github.com/soxoj/maigret/pull/375

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.4.1...v0.4.2

## [0.4.1] - 2022-01-15
* Added dozen of sites, improved submit mode by @soxoj in https://github.com/soxoj/maigret/pull/288
* Bump requests from 2.26.0 to 2.27.0 by @dependabot in https://github.com/soxoj/maigret/pull/292
* changed Bayoushooter to use XenForo and foursquare to use correct checkType by @antomarsi in https://github.com/soxoj/maigret/pull/289
* Bump requests from 2.27.0 to 2.27.1 by @dependabot in https://github.com/soxoj/maigret/pull/293
* Added aparat.com by @soxoj in https://github.com/soxoj/maigret/pull/294
* Fixed BongaCams, links parsing improved by @soxoj in https://github.com/soxoj/maigret/pull/297
* Temporary fix for Twitter (#299) by @soxoj in https://github.com/soxoj/maigret/pull/300
* Fixed TikTok checks (#303) by @soxoj in https://github.com/soxoj/maigret/pull/306
* Bump pycountry from 20.7.3 to 22.1.10 by @dependabot in https://github.com/soxoj/maigret/pull/313
* Pornhub search improved by @soxoj in https://github.com/soxoj/maigret/pull/315
* Codacademy fixed by @soxoj in https://github.com/soxoj/maigret/pull/316
* Bump pytest-asyncio from 0.16.0 to 0.17.0 by @dependabot in https://github.com/soxoj/maigret/pull/314

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.4.0...v0.4.1

## [0.4.0] - 2022-01-03
* Delayed import of requests module, speed check command, reqs updated by @soxoj in https://github.com/soxoj/maigret/pull/189
* Snapcraft yaml added by @soxoj in https://github.com/soxoj/maigret/pull/190
* Create codeql-analysis.yml by @soxoj in https://github.com/soxoj/maigret/pull/191
* Move wiki pages to ReadTheDocs by @egornagornov in https://github.com/soxoj/maigret/pull/194
* Created ReadTheDocs requirements file by @soxoj in https://github.com/soxoj/maigret/pull/195
* Fix incompatible version requirements by @JasperJuergensen in https://github.com/soxoj/maigret/pull/196
* Added link to documentation by @soxoj in https://github.com/soxoj/maigret/pull/198
* Upgraded base docker image by @soxoj in https://github.com/soxoj/maigret/pull/199
* Run CodeQL only aflter merge and each Saturday by @soxoj in https://github.com/soxoj/maigret/pull/201
* Added cascade settings loading from /.maigret/settings.json and ./settings.json by @soxoj in https://github.com/soxoj/maigret/pull/200
* Documentation and settings improved by @soxoj in https://github.com/soxoj/maigret/pull/203
* New config options added by @soxoj in https://github.com/soxoj/maigret/pull/204
* Added export of cli entrypoint by @soxoj in https://github.com/soxoj/maigret/pull/207
* Removed redundant logging by @soxoj in https://github.com/soxoj/maigret/pull/210
* PyInstaller workflow by @soxoj in https://github.com/soxoj/maigret/pull/206
* Create bug.md by @soxoj in https://github.com/soxoj/maigret/pull/213
* Fixed path and names of report files by @soxoj in https://github.com/soxoj/maigret/pull/216
* Box drawing logic improved, added new settings by @soxoj in https://github.com/soxoj/maigret/pull/217
* Fixes for win32 release by @soxoj in https://github.com/soxoj/maigret/pull/218
* Bump six from 1.15.0 to 1.16.0 by @dependabot in https://github.com/soxoj/maigret/pull/221
* Bump flake8 from 3.8.4 to 4.0.1 by @dependabot in https://github.com/soxoj/maigret/pull/219
* Bump aiohttp from 3.7.4 to 3.8.0 by @dependabot in https://github.com/soxoj/maigret/pull/220
* Bump aiohttp-socks from 0.5.5 to 0.6.0 by @dependabot in https://github.com/soxoj/maigret/pull/222
* Bump typing-extensions from 3.7.4.3 to 3.10.0.2 by @dependabot in https://github.com/soxoj/maigret/pull/224
* Bump multidict from 5.1.0 to 5.2.0 by @dependabot in https://github.com/soxoj/maigret/pull/225
* Bump idna from 2.10 to 3.3 by @dependabot in https://github.com/soxoj/maigret/pull/228
* Bump pytest-cov from 2.10.1 to 3.0.0 by @dependabot in https://github.com/soxoj/maigret/pull/227
* Bump mock from 4.0.2 to 4.0.3 by @dependabot in https://github.com/soxoj/maigret/pull/226
* Bump certifi from 2020.12.5 to 2021.10.8 by @dependabot in https://github.com/soxoj/maigret/pull/233
* Bump pytest-httpserver from 1.0.0 to 1.0.2 by @dependabot in https://github.com/soxoj/maigret/pull/232
* Bump lxml from 4.6.3 to 4.6.4 by @dependabot in https://github.com/soxoj/maigret/pull/231
* Bump pefile from 2019.4.18 to 2021.9.3 by @dependabot in https://github.com/soxoj/maigret/pull/229
* Bump pytest-rerunfailures from 9.1.1 to 10.2 by @dependabot in https://github.com/soxoj/maigret/pull/230
* Bump yarl from 1.6.3 to 1.7.2 by @dependabot in https://github.com/soxoj/maigret/pull/237
* Bump async-timeout from 4.0.0 to 4.0.1 by @dependabot in https://github.com/soxoj/maigret/pull/236
* Bump psutil from 5.7.0 to 5.8.0 by @dependabot in https://github.com/soxoj/maigret/pull/234
* Bump jinja2 from 3.0.2 to 3.0.3 by @dependabot in https://github.com/soxoj/maigret/pull/235
* Bump pytest from 6.2.4 to 6.2.5 by @dependabot in https://github.com/soxoj/maigret/pull/238
* Bump tqdm from 4.55.0 to 4.62.3 by @dependabot in https://github.com/soxoj/maigret/pull/242
* Bump arabic-reshaper from 2.1.1 to 2.1.3 by @dependabot in https://github.com/soxoj/maigret/pull/243
* Bump pytest-asyncio from 0.14.0 to 0.16.0 by @dependabot in https://github.com/soxoj/maigret/pull/240
* Bump chardet from 3.0.4 to 4.0.0 by @dependabot in https://github.com/soxoj/maigret/pull/241
* Bump soupsieve from 2.1 to 2.3.1 by @dependabot in https://github.com/soxoj/maigret/pull/239
* Bump aiohttp from 3.8.0 to 3.8.1 by @dependabot in https://github.com/soxoj/maigret/pull/246
* Bump typing-extensions from 3.10.0.2 to 4.0.0 by @dependabot in https://github.com/soxoj/maigret/pull/245
* Bump aiohttp-socks from 0.6.0 to 0.6.1 by @dependabot in https://github.com/soxoj/maigret/pull/249
* Bump aiohttp-socks from 0.6.1 to 0.7.1 by @dependabot in https://github.com/soxoj/maigret/pull/250
* Bump typing-extensions from 4.0.0 to 4.0.1 by @dependabot in https://github.com/soxoj/maigret/pull/253
* Fixed some false positives by @soxoj in https://github.com/soxoj/maigret/pull/254
* Disabled non-working sites by @soxoj in https://github.com/soxoj/maigret/pull/255
* Added false results buttons to reports, fixed some falses by @soxoj in https://github.com/soxoj/maigret/pull/256
* Fixed xHamster, added support of proxies to self-check mode by @soxoj in https://github.com/soxoj/maigret/pull/259
* Disabled non-working sites, updated public sites list by @soxoj in https://github.com/soxoj/maigret/pull/263
* Bump lxml from 4.6.4 to 4.6.5 by @dependabot in https://github.com/soxoj/maigret/pull/266
* Bump lxml from 4.6.5 to 4.7.1 by @dependabot in https://github.com/soxoj/maigret/pull/269
* Bump pytest-httpserver from 1.0.2 to 1.0.3 by @dependabot in https://github.com/soxoj/maigret/pull/270
* Fixed failed tests (thx to Meta aka Facebook) by @soxoj in https://github.com/soxoj/maigret/pull/273
* Fixed votetags, updated issue template by @soxoj in https://github.com/soxoj/maigret/pull/278
* Bump async-timeout from 4.0.1 to 4.0.2 by @dependabot in https://github.com/soxoj/maigret/pull/275
* Fixed some false positives by @soxoj in https://github.com/soxoj/maigret/pull/280
* Bump attrs from 21.2.0 to 21.3.0 by @dependabot in https://github.com/soxoj/maigret/pull/281
* Bump psutil from 5.8.0 to 5.9.0 by @dependabot in https://github.com/soxoj/maigret/pull/282
* Bump attrs from 21.3.0 to 21.4.0 by @dependabot in https://github.com/soxoj/maigret/pull/283

**Full Changelog**: https://github.com/soxoj/maigret/compare/v0.3.1...v0.4.0

## [0.3.1] - 2021-10-31
* fixed false positives
* accelerated maigret start time by 3 times

## [0.3.0] - 2021-06-02
* added support of Tor and I2P sites
* added experimental DNS checking feature
* implemented sorting by data points for reports
* reports fixes

## [0.2.4] - 2021-05-18
* cli output report
* various improvements

## [0.2.3] - 2021-05-12
* added Yelp and yelp_userid support
* tags markup stabilization
* improved errors detection

## [0.2.2] - 2021-05-07
* improved ids extractors
* updated sites and engines
* updates CLI options

## [0.2.1] - 2021-05-02
* fixed json reports generation bug, added tests

## [0.2.0] - 2021-05-02
* added `--retries` option
* added `source` feature for sites' mirrors
* improved `submit` mode
* lot of style and logic fixes

## [0.1.20] - 2021-05-02 [YANKED]

## [0.1.19] - 2021-04-14
* added `--no-progressbar` option
* fixed ascii tree bug
* fixed `python -m maigret` run
* fixed requests freeze with timeout async tasks

## [0.1.18] - 2021-03-30
* some API improvements

## [0.1.17] - 2021-03-30
* simplified maigret search API
* improved documentation
* fixed 403 response code ignoring bug

## [0.1.16] - 2021-03-21
* improved URL parsing mode
* improved sites submit mode
* added uID.me uguid support
* improved requests processing

## [0.1.15] - 2021-03-14
* improved HTML reports
* fixed python-3.6-specific error
* false positives fixes

## [0.1.14] - 2021-02-25
* added JSON export formats
* improved tags markup
* realized username detection in userinfo links
* added DB stats CLI option
* added site submit logic and CLI option
* added Spotify parsing activation
* main logic refactoring
* fixed Dockerfile
* fixed requirements

## [0.1.13] - 2021-02-06
* improved sites list filtering
* pretty console messages
* Yandex services updates
* false positives fixes

## [0.1.12] - 2021-01-28
* added support of custom cookies
* fixed lots of false positives

## [0.1.11] - 2021-01-16
* tags and custom data checks bugfixes
* added parsing activation logic

## [0.1.10] - 2021-01-13
* added report static resources into package

## [0.1.9] - 2021-01-11
* added HTML and PDF report export
* fixed support of Python 3.6
* fixed tags filtering and ranking
* more than 2000 sites supported
* refactored sites and engines logic
* added tests

## [0.1.8] - 2020-12-31
* added XMind export
* more than 1500 sites supported
* parallel processing of requests

## [0.1.7] - 2020-12-11
* fixed proxies support
* fixed aiohttp stuff to prevent python 3.7 bugs
* fixed self-checking database saving error

## [0.1.6] - 2020-12-05
* fixed Dockerfile and README

## [0.1.5] - 2020-12-05 [YANKED]

## [0.1.4] - 2020-12-05 [YANKED]

## [0.1.3] - 2020-12-05 [YANKED]

## [0.1.2] - 2020-12-05 [YANKED]

## [0.1.1] - 2020-12-05 [YANKED]

## [0.1.0] - 2020-12-05
* initial release
