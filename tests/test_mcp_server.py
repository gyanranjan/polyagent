"""Tests for mcp_server tools — no MCP protocol, no network calls.

Tools decorated with @mcp.tool() are still callable as regular Python functions,
so we test them by calling them directly and patching their dependencies.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

from polyagent.runtime.payloads import Envelope, normalize_input

# ---------------------------------------------------------------------------
# Agent tools — Use Case A
# ---------------------------------------------------------------------------


def _make_envelope(status: str = "ok") -> Envelope:
    return normalize_input({"task": "test", "input": {}})


def _mock_run_agent(env: Envelope) -> Envelope:
    return env


class TestWeatherTool:
    def test_weather_tool_returns_envelope_json(self):
        from polyagent.runtime.mcp_server import weather

        mock_env = _make_envelope()
        with patch("polyagent.runtime.mcp_server._run_agent", return_value=mock_env) as mock_ra:
            result = weather(city="Paris")

        parsed = json.loads(result)
        assert parsed["task"] == "test"
        mock_ra.assert_called_once_with("weather", {"task": "weather", "input": {"city": "Paris"}})

    def test_weather_tool_default_city(self):
        from polyagent.runtime.mcp_server import weather

        mock_env = _make_envelope()
        with patch("polyagent.runtime.mcp_server._run_agent", return_value=mock_env) as mock_ra:
            weather()

        _, call_payload = mock_ra.call_args[0]
        assert call_payload["input"]["city"] == "London"


class TestNewsTool:
    def test_news_tool_returns_envelope_json(self):
        from polyagent.runtime.mcp_server import news

        mock_env = _make_envelope()
        with patch("polyagent.runtime.mcp_server._run_agent", return_value=mock_env) as mock_ra:
            result = news()

        parsed = json.loads(result)
        assert "task" in parsed
        mock_ra.assert_called_once_with("news", {"task": "news", "input": {}})


class TestBriefingTool:
    def test_briefing_tool_calls_producer(self):
        from polyagent.runtime.mcp_server import briefing

        mock_env = _make_envelope()
        with patch("polyagent.runtime.mcp_server._run_agent", return_value=mock_env) as mock_ra:
            briefing(city="Tokyo")

        agent_name, _ = mock_ra.call_args[0]
        assert agent_name == "producer"

    def test_briefing_tool_default_city(self):
        from polyagent.runtime.mcp_server import briefing

        mock_env = _make_envelope()
        with patch("polyagent.runtime.mcp_server._run_agent", return_value=mock_env) as mock_ra:
            briefing()

        _, call_payload = mock_ra.call_args[0]
        assert call_payload["input"]["city"] == "London"


# ---------------------------------------------------------------------------
# Primitive tools — Use Case B
# ---------------------------------------------------------------------------


class TestFetchUrlTool:
    def test_fetch_url_returns_content(self):
        from polyagent.runtime.mcp_server import fetch_url

        mock_resp = MagicMock()
        mock_resp.read.return_value = b"hello world"
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)

        with patch("urllib.request.urlopen", return_value=mock_resp):
            result = fetch_url("http://example.com")

        assert result == "hello world"

    def test_fetch_url_passes_timeout(self):
        from polyagent.runtime.mcp_server import fetch_url

        mock_resp = MagicMock()
        mock_resp.read.return_value = b"data"
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)

        with patch("urllib.request.urlopen", return_value=mock_resp) as mock_open:
            fetch_url("http://example.com", timeout=9.5)

        _, kwargs = mock_open.call_args
        assert kwargs.get("timeout") == 9.5 or mock_open.call_args[0][1] == 9.5


class TestReadFileTool:
    def test_read_file_returns_content(self):
        from polyagent.runtime.mcp_server import read_file

        with patch("pathlib.Path.read_text", return_value="file contents"):
            result = read_file("/some/path.txt")

        assert result == "file contents"


class TestTtsTool:
    def test_tts_returns_json_string(self):
        from polyagent.runtime.mcp_server import tts

        with patch("pathlib.Path.write_text"):
            result = tts("hello")

        data = json.loads(result)
        assert "type" in data
        assert "ref" in data
        assert "meta" in data

    def test_tts_default_path(self):
        from polyagent.runtime.mcp_server import tts

        with patch("pathlib.Path.write_text"):
            result = tts("hello")

        data = json.loads(result)
        assert "/tmp/polyagent_tts.txt" in data["ref"]

    def test_tts_custom_path(self):
        from polyagent.runtime.mcp_server import tts

        with patch("pathlib.Path.write_text"):
            result = tts("hello", out_path="/custom/output.txt")

        data = json.loads(result)
        assert "/custom/output.txt" in data["ref"]


class TestRunAgentTool:
    def test_run_agent_tool_round_trips_envelope(self):
        from polyagent.runtime.mcp_server import run_agent_tool

        original = normalize_input({"task": "weather", "input": {"city": "Berlin"}})
        mock_out = normalize_input({"task": "weather", "input": {"city": "Berlin"}})

        with patch("polyagent.runtime.mcp_server._run_agent", return_value=mock_out) as mock_ra:
            result = run_agent_tool("weather", original.model_dump_json())

        parsed = Envelope.model_validate_json(result)
        assert parsed.task == "weather"
        mock_ra.assert_called_once_with("weather", original.model_dump_json())


class TestCallLlmTool:
    def test_call_llm_delegates_to_llm_module(self):
        from polyagent.runtime.mcp_server import call_llm

        with patch("polyagent.runtime.llm.call_llm", return_value="response text") as mock_llm:
            result = call_llm(prompt="Say hi", system="Be nice", provider="anthropic", model="claude-sonnet-4-6")

        assert result == "response text"
        mock_llm.assert_called_once_with(
            "Say hi",
            system="Be nice",
            provider="anthropic",
            model="claude-sonnet-4-6",
            max_tokens=1024,
        )

    def test_call_llm_empty_model_becomes_none(self):
        from polyagent.runtime.mcp_server import call_llm

        with patch("polyagent.runtime.llm.call_llm", return_value="ok") as mock_llm:
            call_llm(prompt="hi", model="")

        _, kwargs = mock_llm.call_args
        assert kwargs["model"] is None
