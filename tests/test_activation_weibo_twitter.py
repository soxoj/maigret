"""Twitter and Weibo activation flows with a mocked HTTP session."""

import logging

import pytest

import maigret.activation as activation
from maigret.sites import MaigretSite


class _FakeResponse:
    def __init__(self, json_data=None, text=""):
        self._json = json_data
        self._text = text

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def json(self, content_type=None):
        return self._json

    async def text(self):
        return self._text


class _FakeSession:
    def __init__(self, response):
        self._response = response
        self.posts = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    def post(self, url, headers=None, data=None, timeout=None):
        self.posts.append(
            {"url": url, "headers": headers, "data": data, "timeout": timeout}
        )
        return self._response


def _patch_session(monkeypatch, session):
    monkeypatch.setattr(activation, "ClientSession", lambda trust_env: session)


def _site(headers=None, activation_conf=None):
    site = MaigretSite(
        "Example",
        {"url": "https://example.com/{username}", "urlMain": "https://example.com"},
    )
    site.headers = headers or {}
    site.activation = activation_conf or {}
    return site


class TestTwitterActivation:
    @pytest.mark.asyncio
    async def test_guest_token_stored_in_dst_header(self, monkeypatch):
        session = _FakeSession(_FakeResponse(json_data={"gt": "token-123"}))
        _patch_session(monkeypatch, session)
        site = _site(
            activation_conf={
                "url": "https://api.twitter.com/1.1/guest/activate.json",
                "src": "gt",
            }
        )
        await activation.ParsingActivator.twitter(site, logging.getLogger("t"))
        assert site.headers["x-guest-token"] == "token-123"

    @pytest.mark.asyncio
    async def test_existing_guest_token_header_is_not_sent(self, monkeypatch):
        session = _FakeSession(_FakeResponse(json_data={"gt": "fresh"}))
        _patch_session(monkeypatch, session)
        site = _site(
            headers={"x-guest-token": "stale", "authorization": "Bearer A"},
            activation_conf={"url": "https://api.twitter.com/guest", "src": "gt"},
        )
        await activation.ParsingActivator.twitter(site, logging.getLogger("t"))
        sent = session.posts[0]["headers"]
        assert "x-guest-token" not in sent
        assert sent["authorization"] == "Bearer A"

    @pytest.mark.asyncio
    async def test_custom_dst_header_is_used(self, monkeypatch):
        session = _FakeSession(_FakeResponse(json_data={"gt": "tok"}))
        _patch_session(monkeypatch, session)
        site = _site(
            activation_conf={"url": "https://api.twitter.com/guest", "src": "gt", "dst": "x-token"}
        )
        await activation.ParsingActivator.twitter(site, logging.getLogger("t"))
        assert site.headers["x-token"] == "tok"
        assert "x-guest-token" not in site.headers

    @pytest.mark.asyncio
    async def test_posts_to_the_activation_url(self, monkeypatch):
        session = _FakeSession(_FakeResponse(json_data={"gt": "tok"}))
        _patch_session(monkeypatch, session)
        site = _site(activation_conf={"url": "https://api.twitter.com/guest", "src": "gt"})
        await activation.ParsingActivator.twitter(site, logging.getLogger("t"))
        assert session.posts[0]["url"] == "https://api.twitter.com/guest"


class TestWeiboActivation:
    @pytest.mark.asyncio
    async def test_sub_subp_cookie_set_from_jsonp_body(self, monkeypatch):
        body = 'visitor_gray_callback({"retcode":20000000,"data":{"sub":"S1","subp":"P1"}})'
        session = _FakeSession(_FakeResponse(text=body))
        _patch_session(monkeypatch, session)
        site = _site(activation_conf={"url": "https://passport.weibo.com/visitor/genvisitor2"})
        await activation.ParsingActivator.weibo(site, logging.getLogger("t"))
        assert site.headers["Cookie"] == "SUB=S1; SUBP=P1"

    @pytest.mark.asyncio
    async def test_existing_cookie_header_is_not_sent(self, monkeypatch):
        body = 'cb({"data":{"sub":"S1","subp":"P1"}})'
        session = _FakeSession(_FakeResponse(text=body))
        _patch_session(monkeypatch, session)
        site = _site(
            headers={"Cookie": "old=1", "User-Agent": "UA"},
            activation_conf={"url": "https://passport.weibo.com/visitor/genvisitor2"},
        )
        await activation.ParsingActivator.weibo(site, logging.getLogger("t"))
        sent = session.posts[0]["headers"]
        assert "Cookie" not in sent
        assert sent["User-Agent"] == "UA"

    @pytest.mark.asyncio
    async def test_missing_tokens_warns_and_sets_no_cookie(self, monkeypatch, caplog):
        session = _FakeSession(_FakeResponse(text="<html>error</html>"))
        _patch_session(monkeypatch, session)
        site = _site(activation_conf={"url": "https://passport.weibo.com/visitor/genvisitor2"})
        logger = logging.getLogger("weibo-test")
        with caplog.at_level(logging.WARNING, logger="weibo-test"):
            await activation.ParsingActivator.weibo(site, logger)
        assert "Cookie" not in site.headers
        assert "Weibo activation failed" in caplog.text

    @pytest.mark.asyncio
    async def test_partial_tokens_set_no_cookie(self, monkeypatch):
        body = 'cb({"data":{"sub":"S1"}})'
        session = _FakeSession(_FakeResponse(text=body))
        _patch_session(monkeypatch, session)
        site = _site(activation_conf={"url": "https://passport.weibo.com/visitor/genvisitor2"})
        await activation.ParsingActivator.weibo(site, logging.getLogger("t"))
        assert "Cookie" not in site.headers

    @pytest.mark.asyncio
    async def test_visitor_form_fields_are_posted(self, monkeypatch):
        body = 'cb({"data":{"sub":"S1","subp":"P1"}})'
        session = _FakeSession(_FakeResponse(text=body))
        _patch_session(monkeypatch, session)
        site = _site(activation_conf={"url": "https://passport.weibo.com/visitor/genvisitor2"})
        await activation.ParsingActivator.weibo(site, logging.getLogger("t"))
        data = session.posts[0]["data"]
        assert data["cb"] == "visitor_gray_callback"
        assert data["from"] == "weibo"
