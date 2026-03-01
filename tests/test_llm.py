"""Tests for polyagent.runtime.llm.call_llm — all mocked, no real API calls."""
from __future__ import annotations

import json
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from polyagent.runtime.llm import call_llm


# ---------------------------------------------------------------------------
# Helpers to build fake SDK modules (SDKs not installed in dev env)
# ---------------------------------------------------------------------------

def _fake_anthropic_module(mock_client: MagicMock) -> ModuleType:
    """Return a minimal fake 'anthropic' module whose Anthropic() returns mock_client."""
    mod = ModuleType("anthropic")
    mod.Anthropic = MagicMock(return_value=mock_client)  # type: ignore[attr-defined]
    return mod


def _fake_openai_module(mock_client: MagicMock) -> ModuleType:
    """Return a minimal fake 'openai' module whose OpenAI() returns mock_client."""
    mod = ModuleType("openai")
    mod.OpenAI = MagicMock(return_value=mock_client)  # type: ignore[attr-defined]
    return mod


def _make_anthropic_response(text: str):
    content_block = SimpleNamespace(text=text)
    return SimpleNamespace(content=[content_block])


def _make_openai_response(text: str):
    message = SimpleNamespace(content=text)
    choice = SimpleNamespace(message=message)
    return SimpleNamespace(choices=[choice])


# ---------------------------------------------------------------------------
# Anthropic
# ---------------------------------------------------------------------------

def test_anthropic_default_model():
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _make_anthropic_response("Hello!")

    with patch.dict("sys.modules", {"anthropic": _fake_anthropic_module(mock_client)}):
        result = call_llm("Say hello", provider="anthropic")

    assert result == "Hello!"
    call_kwargs = mock_client.messages.create.call_args.kwargs
    assert call_kwargs["model"] == "claude-sonnet-4-6"


def test_anthropic_custom_model():
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _make_anthropic_response("Hi!")

    with patch.dict("sys.modules", {"anthropic": _fake_anthropic_module(mock_client)}):
        result = call_llm("Hi", provider="anthropic", model="claude-opus-4-6")

    call_kwargs = mock_client.messages.create.call_args.kwargs
    assert call_kwargs["model"] == "claude-opus-4-6"
    assert result == "Hi!"


def test_anthropic_system_message():
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _make_anthropic_response("Done")

    with patch.dict("sys.modules", {"anthropic": _fake_anthropic_module(mock_client)}):
        call_llm("Do thing", system="You are helpful.", provider="anthropic")

    call_kwargs = mock_client.messages.create.call_args.kwargs
    assert call_kwargs["system"] == "You are helpful."


def test_anthropic_no_system_omits_key():
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _make_anthropic_response("Done")

    with patch.dict("sys.modules", {"anthropic": _fake_anthropic_module(mock_client)}):
        call_llm("Do thing", provider="anthropic")

    call_kwargs = mock_client.messages.create.call_args.kwargs
    assert "system" not in call_kwargs


def test_anthropic_max_tokens_forwarded():
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _make_anthropic_response("Done")

    with patch.dict("sys.modules", {"anthropic": _fake_anthropic_module(mock_client)}):
        call_llm("prompt", provider="anthropic", max_tokens=512)

    assert mock_client.messages.create.call_args.kwargs["max_tokens"] == 512


def test_anthropic_import_error():
    with patch.dict("sys.modules", {"anthropic": None}):
        with pytest.raises(ImportError, match="anthropic"):
            call_llm("hello", provider="anthropic")


# ---------------------------------------------------------------------------
# OpenAI
# ---------------------------------------------------------------------------

def test_openai_default_model():
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _make_openai_response("Hi there!")

    with patch.dict("sys.modules", {"openai": _fake_openai_module(mock_client)}):
        result = call_llm("Say hi", provider="openai")

    assert result == "Hi there!"
    call_kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert call_kwargs["model"] == "gpt-4o"


def test_openai_system_message_prepended():
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _make_openai_response("Done")

    with patch.dict("sys.modules", {"openai": _fake_openai_module(mock_client)}):
        call_llm("Do thing", system="Be brief.", provider="openai")

    messages = mock_client.chat.completions.create.call_args.kwargs["messages"]
    assert messages[0] == {"role": "system", "content": "Be brief."}
    assert messages[1] == {"role": "user", "content": "Do thing"}


def test_openai_no_system_only_user():
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _make_openai_response("Done")

    with patch.dict("sys.modules", {"openai": _fake_openai_module(mock_client)}):
        call_llm("Do thing", provider="openai")

    messages = mock_client.chat.completions.create.call_args.kwargs["messages"]
    assert len(messages) == 1
    assert messages[0]["role"] == "user"


def test_openai_import_error():
    with patch.dict("sys.modules", {"openai": None}):
        with pytest.raises(ImportError, match="openai"):
            call_llm("hello", provider="openai")


# ---------------------------------------------------------------------------
# Ollama
# ---------------------------------------------------------------------------

def _make_ollama_response(text: str) -> bytes:
    return json.dumps({"message": {"content": text}}).encode()


def test_ollama_default_model():
    mock_resp = MagicMock()
    mock_resp.read.return_value = _make_ollama_response("Ollama here!")
    mock_resp.__enter__ = lambda s: s
    mock_resp.__exit__ = MagicMock(return_value=False)

    with patch("polyagent.runtime.llm.urlopen", return_value=mock_resp) as mock_urlopen:
        result = call_llm("Hello", provider="ollama")

    assert result == "Ollama here!"
    req = mock_urlopen.call_args.args[0]
    payload = json.loads(req.data)
    assert payload["model"] == "llama3"


def test_ollama_posts_to_correct_url():
    mock_resp = MagicMock()
    mock_resp.read.return_value = _make_ollama_response("ok")
    mock_resp.__enter__ = lambda s: s
    mock_resp.__exit__ = MagicMock(return_value=False)

    with patch("polyagent.runtime.llm.urlopen", return_value=mock_resp) as mock_urlopen:
        call_llm("prompt", provider="ollama")

    req = mock_urlopen.call_args.args[0]
    assert req.full_url == "http://localhost:11434/api/chat"


def test_ollama_system_in_messages():
    mock_resp = MagicMock()
    mock_resp.read.return_value = _make_ollama_response("done")
    mock_resp.__enter__ = lambda s: s
    mock_resp.__exit__ = MagicMock(return_value=False)

    with patch("polyagent.runtime.llm.urlopen", return_value=mock_resp) as mock_urlopen:
        call_llm("user msg", system="sys msg", provider="ollama")

    req = mock_urlopen.call_args.args[0]
    payload = json.loads(req.data)
    assert payload["messages"][0] == {"role": "system", "content": "sys msg"}
    assert payload["messages"][1] == {"role": "user", "content": "user msg"}


def test_ollama_custom_model():
    mock_resp = MagicMock()
    mock_resp.read.return_value = _make_ollama_response("done")
    mock_resp.__enter__ = lambda s: s
    mock_resp.__exit__ = MagicMock(return_value=False)

    with patch("polyagent.runtime.llm.urlopen", return_value=mock_resp) as mock_urlopen:
        call_llm("prompt", provider="ollama", model="mistral")

    req = mock_urlopen.call_args.args[0]
    payload = json.loads(req.data)
    assert payload["model"] == "mistral"


# ---------------------------------------------------------------------------
# Unknown provider
# ---------------------------------------------------------------------------

def test_unknown_provider_raises_value_error():
    with pytest.raises(ValueError, match="Unknown provider"):
        call_llm("prompt", provider="unknown-llm")
