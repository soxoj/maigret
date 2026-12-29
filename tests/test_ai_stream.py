"""Exercise AI analysis against a local OpenAI-compatible streaming endpoint."""

import asyncio
from unittest.mock import Mock

from aiohttp import web
import pytest

from maigret import ai


@pytest.mark.parametrize(
    "wire",
    [
        b'data: {"choices":[{"delta":{"content":"Hello"}}]}\n\ndata: [DONE]\n\n',
        b'data:{"choices":[{"delta":{"content":"Hello"}}]}\n\ndata:[DONE]\n\n',
        b'data: {"choices":\ndata: [{"delta":{"content":"Hello"}}]}\n\ndata: [DONE]\n\n',
        b': heartbeat\r\nevent: message\r\nid: 1\r\ndata:{"choices":[{"delta":{"content":"Hello"}}]}\r\n\r\ndata:[DONE]\r\n\r\n',
        b'data: {"choices":[{"delta":{"content":"Hello"}}]}\n\ndata: {"choices":[],"usage":{"total_tokens":1}}\n\ndata: [DONE]\n\n',
        b'data: {"choices":[{"delta":{"role":"assistant","content":""}}]}\n\ndata: {"choices":[{"delta":{"content":"Hello"}}]}\n\ndata: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n',
        b'data: not-json\n\ndata: {"choices":[{"delta":{"content":"Hello"}}]}\n\ndata: [DONE]\n\n',
        b'data: {"choices":[{"delta":{"content":"Hello"}}]}\n\ndata:[DONE]\n\ndata: {"choices":[{"delta":{"content":"ignored"}}]}\n\n',
    ],
    ids=[
        "ordinary",
        "optional-space",
        "multiline-data",
        "fields-and-crlf",
        "usage-only-chunk",
        "role-and-finish",
        "malformed-event",
        "stop-at-done",
    ],
)
def test_local_stream_preserves_analysis(wire, monkeypatch, capsys):
    spinner = Mock()
    monkeypatch.setattr(ai, "_Spinner", Mock(return_value=spinner))

    async def run():
        async def completions(request):
            payload = await request.json()
            assert payload["stream"] is True
            assert payload["messages"][-1]["content"] == "Synthetic report"
            response = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
            await response.prepare(request)
            for start in range(0, len(wire), 7):
                await response.write(wire[start : start + 7])
                await asyncio.sleep(0)
            await response.write_eof()
            return response

        app = web.Application()
        app.router.add_post("/v1/chat/completions", completions)
        runner = web.AppRunner(app)
        await runner.setup()
        try:
            site = web.TCPSite(runner, "127.0.0.1", 0)
            await site.start()
            port = runner.addresses[0][1]
            return await ai.get_ai_analysis(
                "synthetic-test-key",
                "Synthetic report",
                api_base_url=f"http://127.0.0.1:{port}/v1",
            )
        finally:
            await runner.cleanup()

    assert asyncio.run(run()) == "Hello"
    assert capsys.readouterr().out == "\nHello\n"
    spinner.start.assert_called_once()
    spinner.stop.assert_called_once()


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        ([b'data: {"a":\n', b"data:1}\n", b"\n"], ['{"a":\n1}']),
        ([b"data: first\n", b"data:second\n", b"\n"], ["first", "second"]),
        ([b"data:  keep one space\n", b"\n"], [" keep one space"]),
        ([b": heartbeat\n", b"event: message\n", b"id: 5\n", b"\n"], []),
        ([b"data: incomplete\n"], ["incomplete"]),
        ([b"data: one\n", b"\n", b"data: two\n", b"\n"], ["one", "two"]),
        ([b" data: ignored\n", b"\n"], []),
    ],
    ids=[
        "join-json",
        "split-unframed-lines",
        "strip-one-space",
        "ignore-metadata",
        "flush-at-eof",
        "reset-between-events",
        "literal-field-name",
    ],
)
def test_event_framing(lines, expected):
    async def content():
        for line in lines:
            yield line

    async def read():
        return [event async for event in ai._stream_events(content())]

    assert asyncio.run(read()) == expected


@pytest.mark.parametrize(
    ("lines", "output"),
    [
        ([], ""),
        ([b'data: {"choices":[{"delta":{"content":"Hello"}}]}\n', b"\n"], "\nHello\n"),
    ],
    ids=["before-first-token", "mid-reply"],
)
@pytest.mark.parametrize("error", [b'{"code":429,"message":"Rate limit exceeded"}', b'"Rate limit exceeded"'])
def test_error_event_fails_the_analysis(lines, output, error, capsys):
    """A reply that fails after the 200 is sent carries the error in an event."""

    async def content():
        for line in lines:
            yield line
        yield b'data: {"error":' + error + b',"choices":[{"delta":{"content":""},"finish_reason":"error"}]}\n'
        yield b"\n"

    async def read():
        await ai._stream_response(Mock(content=content()), Mock(), first_token=True)

    with pytest.raises(RuntimeError, match="^OpenAI API error: Rate limit exceeded$"):
        asyncio.run(read())
    assert capsys.readouterr().out == output


@pytest.mark.parametrize("proxy_url", ["socks5://127.0.0.1:1", "socks5h://127.0.0.1:1"])
def test_ai_request_honors_proxy(proxy_url):
    """With a proxy configured the request must not bypass it and go direct.

    Both SOCKS5 spellings are accepted, as the site checks accept them: the URL
    is normalised before it reaches python-socks, which only knows `socks5://`.
    """
    from aiohttp import web

    reached = []

    async def run():
        async def completions(request):
            reached.append(True)
            return web.Response(text="data: [DONE]\n\n")

        app = web.Application()
        app.router.add_post("/v1/chat/completions", completions)
        runner = web.AppRunner(app)
        await runner.setup()
        try:
            site = web.TCPSite(runner, "127.0.0.1", 0)
            await site.start()
            port = runner.addresses[0][1]
            await ai.get_ai_analysis(
                "synthetic-test-key",
                "Synthetic report",
                api_base_url=f"http://127.0.0.1:{port}/v1",
                proxy=proxy_url,
            )
        finally:
            await runner.cleanup()

    from aiohttp_socks import ProxyConnectionError

    with pytest.raises(ProxyConnectionError):
        asyncio.run(run())
    assert reached == []


def _serve(monkeypatch, handler):
    """Run one request against a local endpoint and return the call result."""
    spinner = Mock()
    monkeypatch.setattr(ai, "_Spinner", Mock(return_value=spinner))

    async def run():
        app = web.Application()
        app.router.add_post("/v1/chat/completions", handler)
        runner = web.AppRunner(app)
        await runner.setup()
        try:
            site = web.TCPSite(runner, "127.0.0.1", 0)
            await site.start()
            port = runner.addresses[0][1]
            return await ai.get_ai_analysis(
                "synthetic-test-key",
                "Synthetic report",
                api_base_url=f"http://127.0.0.1:{port}/v1",
            )
        finally:
            await runner.cleanup()

    return asyncio.run(run())


@pytest.mark.parametrize(
    ("content_type", "body"),
    [
        ("application/json", b'{"error":{"message":"quota exceeded"}}'),
        ("text/html", b"<html><body>502 Bad Gateway</body></html>"),
    ],
    ids=["json-error", "gateway-page"],
)
def test_a_reply_that_is_not_an_event_stream_is_an_error(content_type, body, monkeypatch):
    """A proxy in front of the API answers a JSON error or a gateway page with
    a 200. Streaming that produced no tokens, the run ended with an empty
    analysis and no line saying so."""

    async def handler(request):
        return web.Response(body=body, headers={"Content-Type": content_type})

    with pytest.raises(RuntimeError) as caught:
        _serve(monkeypatch, handler)
    message = str(caught.value)
    assert content_type in message
    assert "quota exceeded" in message or "502 Bad Gateway" in message


def test_a_stream_with_no_tokens_is_an_error(monkeypatch):
    """[DONE] with nothing before it: the analysis is empty, and saying nothing
    left the user waiting for a report that never came."""

    async def handler(request):
        return web.Response(
            body=b"data: [DONE]\n\n", headers={"Content-Type": "text/event-stream"}
        )

    with pytest.raises(RuntimeError) as caught:
        _serve(monkeypatch, handler)
    assert "no analysis" in str(caught.value).lower()
