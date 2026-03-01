from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path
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
            return str(resp.read().decode("utf-8"))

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
    def __init__(
        self,
        server_command: list[str] | None = None,
        server_env: dict[str, str] | None = None,
    ) -> None:
        import sys

        self._server_command = server_command or [
            sys.executable,
            "-m",
            "polyagent.runtime.mcp_server",
        ]
        self._server_env = server_env  # None = inherit os.environ

    async def _call_tool_async(self, tool_name: str, arguments: dict) -> str:
        from mcp import ClientSession
        from mcp.client.stdio import StdioServerParameters, stdio_client

        params = StdioServerParameters(
            command=self._server_command[0],
            args=self._server_command[1:],
            env=self._server_env,
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments=arguments)
                return result.content[0].text  # type: ignore[union-attr]

    def _call_tool(self, tool_name: str, arguments: dict) -> str:
        import asyncio

        return asyncio.run(self._call_tool_async(tool_name, arguments))

    def fetch_url(self, url: str, timeout: float = 5.0) -> str:
        return self._call_tool("fetch_url", {"url": url, "timeout": timeout})

    def read_file(self, path: str) -> str:
        return self._call_tool("read_file", {"path": path})

    def tts(self, text: str, out_path: str | None = None) -> dict:
        import json

        return dict(json.loads(self._call_tool("tts", {"text": text, "out_path": out_path or ""})))

    def run_agent(self, agent_name: str, envelope: Envelope) -> Envelope:
        raw = self._call_tool(
            "run_agent_tool",
            {"agent_name": agent_name, "envelope_json": envelope.model_dump_json()},
        )
        return Envelope.model_validate_json(raw)

    def call_llm(
        self,
        prompt: str,
        *,
        system: str = "",
        provider: str = "anthropic",
        model: str | None = None,
        max_tokens: int = 1024,
    ) -> str:
        return self._call_tool(
            "call_llm",
            {
                "prompt": prompt,
                "system": system,
                "provider": provider,
                "model": model or "",
                "max_tokens": max_tokens,
            },
        )
