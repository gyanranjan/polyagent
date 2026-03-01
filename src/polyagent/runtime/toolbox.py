from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Callable
from urllib.request import urlopen

from polyagent.runtime.payloads import Envelope


class Toolbox(ABC):
    @abstractmethod
    def fetch_url(self, url: str, timeout: float = 5.0) -> str:
        raise NotImplementedError

    @abstractmethod
    def tts(self, text: str, out_path: str | None = None) -> dict:
        raise NotImplementedError

    @abstractmethod
    def read_file(self, path: str) -> str:
        raise NotImplementedError

    @abstractmethod
    def run_agent(self, agent_name: str, envelope: Envelope) -> Envelope:
        raise NotImplementedError

    @abstractmethod
    def call_llm(
        self,
        prompt: str,
        *,
        system: str = "",
        provider: str = "anthropic",
        model: str | None = None,
        max_tokens: int = 1024,
    ) -> str:
        raise NotImplementedError


class ToolboxLocal(Toolbox):
    def __init__(self, runner: Callable[[str, Envelope], Envelope] | None = None) -> None:
        self._runner = runner

    def fetch_url(self, url: str, timeout: float = 5.0) -> str:
        with urlopen(url, timeout=timeout) as resp:  # nosec B310
            return resp.read().decode("utf-8")

    def tts(self, text: str, out_path: str | None = None) -> dict:
        target = Path(out_path or "/tmp/polyagent_tts.txt")
        target.write_text(text, encoding="utf-8")
        return {"type": "tts.text", "ref": str(target), "meta": {"length": len(text)}}

    def read_file(self, path: str) -> str:
        return Path(path).read_text(encoding="utf-8")

    def run_agent(self, agent_name: str, envelope: Envelope) -> Envelope:
        if not self._runner:
            raise RuntimeError("No agent runner configured in ToolboxLocal")
        return self._runner(agent_name, envelope)

    def call_llm(
        self,
        prompt: str,
        *,
        system: str = "",
        provider: str = "anthropic",
        model: str | None = None,
        max_tokens: int = 1024,
    ) -> str:
        from polyagent.runtime.llm import call_llm  # local import avoids circular dep

        return call_llm(prompt, system=system, provider=provider, model=model, max_tokens=max_tokens)


class ToolboxMCP(Toolbox):
    def fetch_url(self, url: str, timeout: float = 5.0) -> str:
        raise NotImplementedError("TODO: wire fetch_url through MCP transport")

    def tts(self, text: str, out_path: str | None = None) -> dict:
        raise NotImplementedError("TODO: wire tts through MCP transport")

    def read_file(self, path: str) -> str:
        raise NotImplementedError("TODO: wire read_file through MCP transport")

    def run_agent(self, agent_name: str, envelope: Envelope) -> Envelope:
        raise NotImplementedError("TODO: wire run_agent through MCP orchestrator")

    def call_llm(
        self,
        prompt: str,
        *,
        system: str = "",
        provider: str = "anthropic",
        model: str | None = None,
        max_tokens: int = 1024,
    ) -> str:
        raise NotImplementedError("TODO: wire call_llm through MCP")
