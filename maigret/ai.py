"""Maigret AI Analysis Module

Provides AI-powered analysis of search results using OpenAI-compatible APIs.
"""

import json
import os
import sys
import threading

import aiohttp

from .checking import PYTHON_SOCKS_TRANSPORT, normalize_proxy_scheme


def load_ai_prompt() -> str:
    """Load the AI system prompt from the resources directory."""
    maigret_path = os.path.dirname(os.path.realpath(__file__))
    prompt_path = os.path.join(maigret_path, "resources", "ai_prompt.txt")
    with open(prompt_path, "r", encoding="utf-8") as f:
        return f.read()


def resolve_api_key(settings) -> str | None:
    """Resolve OpenAI API key from settings or environment variable.

    Priority: settings.openai_api_key > OPENAI_API_KEY env var.
    """
    key = getattr(settings, "openai_api_key", None)
    if key:
        return key
    return os.environ.get("OPENAI_API_KEY")


def _write_encodable(stream, text: str) -> None:
    """Write text the stream's encoding may not be able to represent.

    Same shape as notify._print_encodable, for a stream write rather than a
    print. On Windows, Python takes stdout's encoding from the process ANSI
    codepage, cp1252 on a default install. stdout's error handler is
    surrogateescape, which rescues lone surrogates only -- an ordinary
    unencodable character still raises. PYTHONIOENCODING cannot rescue the
    PyInstaller build, which ignores PYTHON* environment variables.
    """
    try:
        stream.write(text)
    except UnicodeEncodeError:
        encoding = getattr(stream, "encoding", None) or "ascii"
        stream.write(text.encode(encoding, errors="replace").decode(encoding, errors="replace"))


def _frames_for(stream, frames, fallback):
    """Pick a frame set the stream can actually render.

    The braille frames are not in cp1252, the ANSI codepage of a stock Windows
    install. Unlike stdout, stderr's error handler is backslashreplace, so
    writing one never raised: it printed the escape, and the animation became a
    column of literal ⠋. Encoding with replacement would only leave a row
    of '?' spinning, so fall back to frames that carry.
    """
    encoding = getattr(stream, "encoding", None) or "ascii"
    try:
        "".join(frames).encode(encoding)
    except (UnicodeEncodeError, LookupError):
        return fallback
    return frames


class _Spinner:
    """Simple animated spinner for terminal output."""

    FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
    ASCII_FRAMES = ["|", "/", "-", "\\"]

    def __init__(self, text=""):
        self.text = text
        self._stop = threading.Event()
        self._thread = None
        self._frames = _frames_for(sys.stderr, self.FRAMES, self.ASCII_FRAMES)

    def start(self):
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()

    def _spin(self):
        i = 0
        while not self._stop.is_set():
            frame = self._frames[i % len(self._frames)]
            sys.stderr.write(f"\r{frame} {self.text}")
            sys.stderr.flush()
            i += 1
            self._stop.wait(0.08)

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join()
        sys.stderr.write("\r\033[2K")
        sys.stderr.flush()


async def _check_response(resp):
    """Raise descriptive errors for non-success HTTP responses."""
    if resp.status == 401:
        raise RuntimeError("Invalid OpenAI API key (HTTP 401)")
    if resp.status == 429:
        raise RuntimeError("OpenAI API rate limit exceeded (HTTP 429)")
    if resp.status != 200:
        body = await resp.text()
        raise RuntimeError(f"OpenAI API error (HTTP {resp.status}): {body[:500]}")


def _event_payloads(data):
    """Return the payloads carried by one event's data fields."""
    joined = "\n".join(data)
    if len(data) < 2:
        return [joined]
    try:
        json.loads(joined)
    except json.JSONDecodeError:
        # Some servers send data: lines without blank lines between them.
        return list(data)
    return [joined]


async def _stream_events(content):
    """Join SSE data fields before decoding a completion chunk."""
    data: list[str] = []
    async for line in content:
        decoded = line.decode("utf-8").rstrip("\r\n")
        if not decoded:
            if data:
                for payload in _event_payloads(data):
                    yield payload
                data = []
            continue
        field, _, value = decoded.partition(":")
        if field == "data":
            data.append(value[1:] if value.startswith(" ") else value)
    if data:
        for payload in _event_payloads(data):
            yield payload


async def _stream_response(resp, spinner, first_token):
    """Stream tokens from resp, display them, and return (first_token, full_analysis)."""
    full_response = []
    async for data_str in _stream_events(resp.content):
        if data_str == "[DONE]":
            break
        try:
            chunk = json.loads(data_str)
        except json.JSONDecodeError:
            continue
        error = chunk.get("error")
        if error:
            # The 200 is already sent when a reply fails halfway, so the server
            # reports it as an event instead of an HTTP status.
            if not first_token:
                print()
            message = error.get("message") if isinstance(error, dict) else None
            raise RuntimeError(f"OpenAI API error: {str(message or error)[:500]}")
        choices = chunk.get("choices", [])
        if not choices:
            continue
        delta = choices[0].get("delta", {})
        content = delta.get("content", "")
        if not content:
            continue
        if first_token:
            spinner.stop()
            print()
            first_token = False
        # The model's reply is arbitrary text: an OSINT run on an international
        # username routinely comes back with Cyrillic or CJK. Writing it straight
        # raised UnicodeEncodeError out of this coroutine and ended the analysis
        # mid-sentence, with the tokens already printed left on screen.
        _write_encodable(sys.stdout, content)
        sys.stdout.flush()
        full_response.append(content)
    return first_token, "".join(full_response)


async def get_ai_analysis(
    api_key: str,
    markdown_report: str,
    model: str = "gpt-4o",
    api_base_url: str = "https://api.openai.com/v1",
    proxy: str | None = None,
) -> str:
    """Send the markdown report to an OpenAI-compatible API and return the analysis.

    Uses streaming to display tokens as they arrive.
    When proxy is set, the request goes through it like every other Maigret request.
    Raises on HTTP errors with descriptive messages.
    """
    system_prompt = load_ai_prompt()

    url = f"{api_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "stream": True,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": markdown_report},
        ],
    }

    spinner = _Spinner("Analysing the data with AI...")
    spinner.start()
    first_token = True

    try:
        connector = None
        if proxy:
            from aiohttp_socks import ProxyConnector

            # The site checks pass their proxy through this same normalisation
            # before handing it to python-socks, which only knows the
            # `socks5://` spelling: `socks5h://` would otherwise fail with
            # "Invalid scheme component: socks5h" (#3631).
            connector = ProxyConnector.from_url(
                normalize_proxy_scheme(proxy, PYTHON_SOCKS_TRANSPORT)
            )
        async with aiohttp.ClientSession(connector=connector) as session:
            async with session.post(url, json=payload, headers=headers) as resp:
                await _check_response(resp)
                # A proxy, a gateway or a provider's error route answers a JSON
                # error or an HTML page with a 200. None of it is an event
                # stream, so streaming it produced no tokens and the run ended
                # with an empty analysis and nothing said about it.
                content_type = (resp.headers.get("Content-Type") or "").lower()
                if "event-stream" not in content_type:
                    body = await resp.text()
                    raise RuntimeError(
                        f"OpenAI API answered HTTP {resp.status} with "
                        f"{content_type or 'no content type'} instead of an event "
                        f"stream: {body[:500]}"
                    )
                first_token, analysis = await _stream_response(resp, spinner, first_token)
    except Exception:
        spinner.stop()
        raise

    if first_token:
        # No tokens received — stop spinner anyway
        spinner.stop()

    if not analysis.strip():
        # The stream ended without a single token: an empty analysis is a
        # failure, not a result, and staying silent left the user waiting for a
        # report that was never coming.
        raise RuntimeError("OpenAI API returned no analysis")

    print()
    return analysis
