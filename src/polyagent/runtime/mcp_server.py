from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from polyagent.runtime.cli_runtime import run_agent as _run_agent

mcp = FastMCP("polyagent")

# --- Agent tools (Use Case A) ---


@mcp.tool()
def weather(city: str = "London") -> str:
    """Get current weather for a city."""
    return _run_agent("weather", {"task": "weather", "input": {"city": city}}).model_dump_json()


@mcp.tool()
def news() -> str:
    """Fetch top 3 Hacker News stories."""
    return _run_agent("news", {"task": "news", "input": {}}).model_dump_json()


@mcp.tool()
def briefing(city: str = "London") -> str:
    """Run the full weather + news daily briefing pipeline."""
    return _run_agent("producer", {"task": "briefing", "input": {"city": city}}).model_dump_json()


# --- Primitive tools (Use Case B, called by ToolboxMCP) ---


@mcp.tool()
def fetch_url(url: str, timeout: float = 5.0) -> str:
    """Fetch content from a URL."""
    from urllib.request import urlopen

    with urlopen(url, timeout=timeout) as resp:  # nosec B310
        return str(resp.read().decode("utf-8"))


@mcp.tool()
def read_file(path: str) -> str:
    """Read a local file."""
    from pathlib import Path

    return Path(path).read_text(encoding="utf-8")


@mcp.tool()
def tts(text: str, out_path: str = "") -> str:
    """Write text to file (TTS stub). Returns JSON string {type, ref, meta}."""
    import json
    from pathlib import Path

    target = Path(out_path or "/tmp/polyagent_tts.txt")
    target.write_text(text, encoding="utf-8")
    return json.dumps({"type": "tts.text", "ref": str(target), "meta": {"length": len(text)}})


@mcp.tool()
def run_agent_tool(agent_name: str, envelope_json: str) -> str:
    """Run any named agent. Input/output are Envelope JSON strings."""
    return _run_agent(agent_name, envelope_json).model_dump_json()


@mcp.tool()
def call_llm(
    prompt: str,
    system: str = "",
    provider: str = "anthropic",
    model: str = "",
    max_tokens: int = 1024,
) -> str:
    """Call an LLM provider."""
    from polyagent.runtime.llm import call_llm as _call_llm

    return _call_llm(
        prompt,
        system=system,
        provider=provider,
        model=model or None,
        max_tokens=max_tokens,
    )


if __name__ == "__main__":
    mcp.run()
