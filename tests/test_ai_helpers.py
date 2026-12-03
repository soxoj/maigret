"""AI helper functions: API key resolution, HTTP error mapping, frame picking."""

import pytest

from maigret.ai import _check_response, _frames_for, resolve_api_key
from maigret.settings import Settings


class TestResolveApiKey:
    def test_settings_key_wins_over_environment(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "env-key")
        settings = Settings()
        settings.openai_api_key = "settings-key"
        assert resolve_api_key(settings) == "settings-key"

    def test_environment_used_when_settings_empty(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "env-key")
        assert resolve_api_key(Settings()) == "env-key"

    def test_none_when_neither_source_has_a_key(self, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        assert resolve_api_key(Settings()) is None

    def test_settings_without_the_attribute_fall_back_to_env(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "env-key")

        class Bare:
            pass

        assert resolve_api_key(Bare()) == "env-key"


class _FakeResponse:
    def __init__(self, status, body=""):
        self.status = status
        self._body = body

    async def text(self):
        return self._body


class TestCheckResponse:
    @pytest.mark.asyncio
    async def test_200_passes(self):
        await _check_response(_FakeResponse(200))

    @pytest.mark.asyncio
    async def test_401_names_the_api_key(self):
        with pytest.raises(RuntimeError, match="Invalid OpenAI API key"):
            await _check_response(_FakeResponse(401))

    @pytest.mark.asyncio
    async def test_429_names_the_rate_limit(self):
        with pytest.raises(RuntimeError, match="rate limit"):
            await _check_response(_FakeResponse(429))

    @pytest.mark.asyncio
    async def test_other_status_includes_code_and_body(self):
        with pytest.raises(RuntimeError, match=r"HTTP 500.*boom"):
            await _check_response(_FakeResponse(500, body="boom"))

    @pytest.mark.asyncio
    async def test_long_error_bodies_are_truncated(self):
        with pytest.raises(RuntimeError) as excinfo:
            await _check_response(_FakeResponse(502, body="x" * 1000))
        assert len(str(excinfo.value)) < 600


class TestFramesFor:
    def test_braille_kept_when_stream_encodes_it(self):
        class Stream:
            encoding = "utf-8"

        frames = ["⠋", "⠙"]
        assert _frames_for(Stream(), frames, ["|"]) is frames

    def test_fallback_when_stream_cannot_encode_braille(self):
        class Stream:
            encoding = "cp1252"

        assert _frames_for(Stream(), ["⠋"], ["|"]) == ["|"]

    def test_missing_encoding_defaults_to_ascii_check(self):
        class Stream:
            encoding = None

        assert _frames_for(Stream(), ["⠋"], ["|"]) == ["|"]

    def test_bogus_encoding_name_falls_back(self):
        class Stream:
            encoding = "not-a-codec"

        assert _frames_for(Stream(), ["a"], ["|"]) == ["|"]
