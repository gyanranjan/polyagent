# polyagent

Production-grade Python framework for building replaceable AI agents. Brings together multi-provider LLM support (Anthropic, OpenAI, Ollama), a versioned A2A envelope contract, a pluggable toolbox layer, and subprocess-safe multi-agent orchestration — without locking you into any one runtime or provider.

This repository has **no runtime dependency** on `../polyagent-skills`. You can optionally reference that repo for prompts/process guidance only.

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"       # base development
pip install -e ".[dev,mcp]"   # with MCP server support
pytest
```

## Demo

Run the weather agent for a specific city:

```bash
polyagent run weather --input '{"task":"weather","input":{"city":"London"}}'
```

Run the news agent (fetches top Hacker News stories):

```bash
polyagent run news --input '{"task":"news","input":{}}'
```

Run the producer pipeline (weather + news daily briefing):

```bash
polyagent run producer --input '{"task":"briefing","input":{"city":"Tokyo"}}'
```

## Built-in Agents

| Agent | Input | Does | Output key |
|---|---|---|---|
| `weather` | `{"city": "London"}` | Fetches current weather from [wttr.in](https://wttr.in) | `outputs.weather` |
| `news` | `{}` | Fetches top 3 stories from [Hacker News](https://hacker-news.firebaseio.com) | `outputs.news` |
| `producer` | `{"city": "London"}` | Orchestrates weather → news and combines into a daily briefing | `outputs.briefing` |

The `weather` agent hands off to `news` via `handoff.next_agent`. The `producer` orchestrates both via subprocess and aggregates results.

## MCP Integration

polyagent exposes its agents as MCP tools for Claude Desktop or Claude Code.

### Start the server

```bash
pip install -e ".[mcp]"
polyagent mcp-serve
```

### Claude Desktop config

```json
{"mcpServers": {"polyagent": {"command": "polyagent", "args": ["mcp-serve"]}}}
```

Available tools: `weather`, `news`, `briefing`, `fetch_url`, `read_file`, `tts`,
`run_agent_tool`, `call_llm`. See [docs/SPEC.md](docs/SPEC.md) for details.

## Scaffold a New Agent

```bash
polyagent new my_agent
polyagent list
polyagent run my_agent --input '{"task":"demo","input":{"text":"hello"}}'
```

Scaffold output:

- `agents/<agent_name>/agent.py`
- `agents/<agent_name>/prompt.txt`
- `agents/<agent_name>/config.example.yaml`
- `agents/<agent_name>/test_<agent_name>.py`

## Contract: A2A Envelope v1.0

All agents implement:

```python
handle(envelope: Envelope, toolbox: Toolbox) -> Envelope
```

Contract fields are validated strictly with Pydantic (`extra="forbid"`).

- `contract_version` defaults to `"1.0"`
- `status` is `ok|error`
- `errors[]` must be populated when `status` is `error`
- `trace_id` is preserved across `producer` → `weather` → `news`

See [docs/SPEC.md](docs/SPEC.md) for full schema, flow diagrams, and acceptance criteria.

## Replaceability Model

- **Agent replaceability**: Producer calls downstream agents through a runtime runner + registry/dynamic loader. No direct imports of `weather`/`news` inside producer.
- **Runtime replaceability**: Agent logic is OpenClaw-agnostic. Runtime adapters isolate IO (`cli_runtime.py`, `openclaw_adapter.py`).
- **Tool replaceability**: Agents depend on `Toolbox` interface only. `ToolboxLocal` has direct implementations. `ToolboxMCP` routes all tool calls through an MCP stdio subprocess.

## OpenClaw Integration (Thin Adapter)

Use the adapter runtime to consume stdin/file envelopes and emit envelope JSON to stdout:

```bash
polyagent openclaw-adapter --agent producer --input-file ./input.json --artifact ref://example
# or
cat input.json | polyagent openclaw-adapter --agent producer
```

Minimal config example is included in:

- `src/polyagent/runtime/openclaw_adapter.example.yaml`

This file is a baseline and may require environment-specific adjustment (paths, auth, invocation contract).

## Development

```bash
pip install -e ".[dev,mcp]"
ruff check src/ tests/ && ruff format --check src/ tests/ && mypy src/polyagent/ && pytest -v
```

## Repository Layout

```text
polyagent/
  README.md
  pyproject.toml
  docs/
    SPEC.md
  src/polyagent/
    cli.py
    registry.py
    runtime/
      cli_runtime.py
      openclaw_adapter.py
      subprocess_runner.py
      payloads.py
      logging.py
      toolbox.py
      mcp_server.py             ← MCP server (FastMCP, 8 tools)
    templates/
      agent_basic/
        agent.py
        prompt.txt
        config.example.yaml
        test_template.py
    agents/
      weather/agent.py      ← fetches weather via wttr.in
      news/agent.py         ← fetches top stories via Hacker News API
      producer/agent.py     ← orchestrates weather + news into a briefing
  tests/
    test_payloads.py
    test_weather.py
    test_news.py
    test_producer.py
    test_mcp_server.py          ← 14 MCP tool tests
  .github/workflows/ci.yml      ← lint + type-check + test
  CHANGELOG.md
```
