from __future__ import annotations

from pathlib import Path

import typer

from polyagent import registry
from polyagent.runtime.cli_runtime import run_agent
from polyagent.runtime.openclaw_adapter import execute as execute_openclaw

app = typer.Typer(help="polyagent blueprint CLI")


@app.command("list")
def list_agents_cmd() -> None:
    for name in registry.list_agents():
        typer.echo(name)


@app.command("run")
def run_cmd(
    agent_name: str,
    input_value: str = typer.Option(None, "--input", help="JSON string or raw text"),
    input_file: str = typer.Option(None, "--input-file", help="Path to input text/json"),
    input_json: str = typer.Option(None, "--input-json", hidden=True),
) -> None:
    if input_json is not None:
        payload = input_json
    elif input_file:
        payload = Path(input_file).read_text(encoding="utf-8")
    else:
        payload = input_value if input_value is not None else '{"task":"default","input":{}}'

    result = run_agent(agent_name, payload)
    typer.echo(result.model_dump_json())


@app.command("new")
def new_cmd(agent_name: str) -> None:
    templates_dir = Path(__file__).parent / "templates" / "agent_basic"
    target_dir = Path.cwd() / "agents" / agent_name
    target_dir.mkdir(parents=True, exist_ok=False)

    substitutions = {"{{agent_name}}": agent_name}

    for src in templates_dir.iterdir():
        content = src.read_text(encoding="utf-8")
        for key, value in substitutions.items():
            content = content.replace(key, value)

        target_name = src.name
        if src.name == "test_template.py":
            target_name = f"test_{agent_name}.py"

        (target_dir / target_name).write_text(content, encoding="utf-8")

    typer.echo(str(target_dir))


@app.command("mcp-serve")
def mcp_serve_cmd() -> None:
    """Start the polyagent MCP server (stdio transport).

    Exposes polyagent agents as MCP tools for Claude Desktop, Claude Code,
    or any MCP-compatible client.

    Claude Desktop config (~/.claude/claude_desktop_config.json):
        {"mcpServers": {"polyagent": {"command": "polyagent", "args": ["mcp-serve"]}}}
    """
    try:
        from polyagent.runtime.mcp_server import mcp
    except ImportError:
        typer.echo("MCP not installed. Run: pip install 'polyagent[mcp]'", err=True)
        raise typer.Exit(code=1) from None
    mcp.run()


@app.command("openclaw-adapter")
def openclaw_adapter_cmd(
    agent: str = typer.Option(..., "--agent"),
    input_file: str = typer.Option(None, "--input-file"),
    artifact: list[str] = typer.Option(None, "--artifact"),  # noqa: B008
) -> None:
    typer.echo(execute_openclaw(agent, input_file=input_file, artifacts=artifact or []))


if __name__ == "__main__":
    app()
