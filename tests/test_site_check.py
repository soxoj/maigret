import pytest

from utils.site_check import parse_headers_arg


def test_parse_headers_arg_accepts_a_json_object():
    assert parse_headers_arg('{"Cookie": "a=b"}') == {"Cookie": "a=b"}


def test_parse_headers_arg_rejects_broken_json():
    with pytest.raises(ValueError, match="not valid JSON"):
        parse_headers_arg("{not json")


@pytest.mark.parametrize("value", ['["a"]', '"a"', "1", "null"])
def test_parse_headers_arg_rejects_non_objects(value):
    with pytest.raises(ValueError, match="must be a JSON object"):
        parse_headers_arg(value)


@pytest.mark.asyncio
async def test_find_valid_username_forwards_timeout(monkeypatch):
    import utils.site_check as sc

    seen = []

    async def fake_check(url, headers=None, **kwargs):
        seen.append(kwargs.get("timeout"))
        return {"status": 404, "markers": {}}

    monkeypatch.setattr(sc, "check_url_aiohttp", fake_check)

    await sc.find_valid_username("https://x/{username}", usernames=["a", "b"], timeout=7)

    assert seen == [7, 7]


@pytest.mark.asyncio
async def test_compare_users_forwards_timeout(monkeypatch):
    import utils.site_check as sc

    seen = []

    async def fake_check(url, headers=None, **kwargs):
        seen.append(kwargs.get("timeout"))
        return {
            "url": url,
            "status": 200,
            "final_url": url,
            "redirects": [],
            "content_length": 1,
            "title": "t",
            "error": None,
            "markers": {},
        }

    monkeypatch.setattr(sc, "check_url_aiohttp", fake_check)

    await sc.compare_users_aiohttp("https://x/{username}", "a", "b", timeout=9)

    assert seen == [9, 9]
