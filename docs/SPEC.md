# SPEC: polyagent

## Goals

- Provide a reusable factory for contract-driven agents.
- Guarantee replaceability across agents, runtime adapters, and tool backends.
- Ship working examples (`weather`, `news`, `producer`) with tests.

## Non-Goals

- Tight runtime coupling to OpenClaw internals.
- Hard-coded agent imports in orchestration logic.

---

## Built-in Agents

| Agent | Purpose | External API | Output key |
|---|---|---|---|
| `weather` | Fetches current weather for a city | `wttr.in/{city}?format=j1` (free, no key) | `outputs.weather` |
| `news` | Fetches top 3 Hacker News stories | `hacker-news.firebaseio.com` (free, no key) | `outputs.news` |
| `producer` | Orchestrates weather → news, returns daily briefing | none (calls the above two) | `outputs.briefing` |

### `weather` agent

Input: `envelope.input["city"]` (defaults to `"London"`)

Output shape:
```json
{
  "weather": {
    "city": "London",
    "temp_c": "15",
    "feels_like_c": "13",
    "description": "Partly cloudy",
    "humidity": "72"
  }
}
```

On success sets `handoff.next_agent = "news"`.

### `news` agent

Input: none required (terminal agent, ignores handoff suggestion from upstream)

Output shape:
```json
{
  "news": {
    "source": "Hacker News",
    "top_stories": [
      { "title": "...", "url": "...", "score": 420 }
    ]
  }
}
```

On success sets `handoff.next_agent = null` (end of pipeline).

### `producer` agent

Input: `envelope.input["city"]` (forwarded to weather agent)

Output shape:
```json
{
  "briefing": {
    "weather": { ... },
    "news": { ... }
  }
}
```

Orchestrates `weather` then `news` via `toolbox.run_agent()` (subprocess). Preserves `trace_id` across both calls.

---

## Envelope Contract (v1.0)

```json
{
  "contract_version": "1.0",
  "run_id": "<uuid>",
  "trace_id": "<uuid>",
  "timestamp": "<iso8601>",
  "source": "<string>",
  "task": "<string>",
  "input": {},
  "artifacts": [
    { "type": "...", "ref": "...", "meta": {} }
  ],
  "outputs": {},
  "handoff": { "next_agent": "<string|null>", "reason": "<string>" },
  "status": "ok|error",
  "errors": [
    { "code": "...", "message": "...", "details": {} }
  ]
}
```

Validation rules:

- `contract_version` default is `"1.0"` and restricted to `"1.0"`.
- Strict schema (`extra="forbid"`) on all envelope models — unknown fields are rejected.
- `run_id` and `trace_id` are auto-generated UUIDs if not provided.
- `trace_id` is preserved by the orchestrating agent across all downstream subprocess calls.
- `status=error` requires at least one item in `errors[]`.
- `handoff.next_agent=null` signals end of pipeline.

### `normalize_input` — Input Normalization Rules

`normalize_input(payload, source)` in `payloads.py` accepts multiple raw input forms and always returns a valid `Envelope`:

| Input type | Behaviour |
|---|---|
| `Envelope` instance | Returned as-is |
| JSON string with `task` key | Parsed and built as a minimal `Envelope` |
| JSON string (full envelope) | `Envelope.model_validate()` — strict parse |
| Raw string (non-JSON) | Wrapped into `Envelope(task="raw_input", input={"text": ...})` |
| Empty string                          | Wrapped as raw_input with input={"text": ""}        |
| JSON failing full-envelope validation | Falls back to raw-text wrapping                     |
| `dict` with `task` (no `run_id`) | Built as minimal `Envelope` |
| `dict` (full) | `Envelope.model_validate()` |

---

## System Context

```mermaid
graph LR
  U[User or OpenClaw] --> CLI[polyagent CLI]
  CLI --> R[Runtime: cli_runtime.run_agent]
  R --> N[normalize_input → Envelope]
  N --> Reg[Registry: load_agent]
  Reg -->|built-in| BI[polyagent.agents.name.agent]
  Reg -->|filesystem| FS[./agents/name/agent.py]
  BI --> H["handle(envelope, toolbox)"]
  FS --> H
  H --> TL[ToolboxLocal]
  TL -->|run_agent call| SP[subprocess_runner]
  SP -->|re-spawns| CLI
  TL --> Tools[fetch_url / read_file / tts]
```

---

## Data Flow: Simple Agent

Request path for `polyagent run weather --input '{"task":"weather","input":{"city":"London"}}'`:

```
1. cli.py run_cmd()
      │  payload = '--input' string
      ▼
2. cli_runtime.run_agent("weather", payload)
      │  normalize_input(payload, source="cli")  →  Envelope
      │  log_event(trace_id, "weather", "input_received", "ok")
      │  registry.load_agent("weather")
      │      └─ tries polyagent.agents.weather.agent  [found → returns handle fn]
      │         fallback: ./agents/weather/agent.py   [filesystem]
      │  toolbox = ToolboxLocal(runner=run_agent_subprocess)
      │  log_event(trace_id, "weather", "agent_start", "ok")
      │  result = handle(envelope, toolbox)
      │      └─ toolbox.fetch_url("https://wttr.in/London?format=j1")
      │      └─ parses JSON → builds outputs["weather"]
      │  Envelope.model_validate(result)            [re-validates output]
      │  log_event(trace_id, "weather", "agent_done", status)
      ▼
3. cli.py prints result.model_dump_json() to stdout
```

---

## Data Flow: Producer Pipeline (Orchestrator)

Request path for `polyagent run producer --input '{"task":"briefing","input":{"city":"London"}}'`:

```
1. cli.py run_cmd()
      ▼
2. cli_runtime.run_agent("producer", payload)
      │  normalize_input → Envelope (trace_id = T1)
      │  registry.load_agent("producer") → producer.handle
      │  toolbox = ToolboxLocal(runner=run_agent_subprocess)
      ▼
3. producer.handle(envelope, toolbox)
      │  log_event(T1, "producer", "pipeline_start", "ok")
      │
      │  ┌─ toolbox.run_agent("weather", envelope)
      │  │       │
      │  │       ▼  [ToolboxLocal delegates to run_agent_subprocess]
      │  │  subprocess: python -m polyagent.cli run weather --input-json <envelope_json>
      │  │       │
      │  │       │  [new process — full CLI → runtime → registry loop]
      │  │       │  normalize_input(envelope_json) → Envelope
      │  │       │  registry.load_agent("weather") → weather.handle
      │  │       │  weather.handle(envelope, toolbox)
      │  │       │      └─ fetch_url("https://wttr.in/London?format=j1")
      │  │       │      └─ outputs["weather"] = {temp_c, description, ...}
      │  │       │      └─ handoff.next_agent = "news"
      │  │       │  prints result JSON to stdout
      │  │       ▼
      │  │  subprocess_runner parses stdout → weather_env
      │  │  producer sets weather_env.trace_id = T1   [trace preserved]
      │  │
      │  ├─ toolbox.run_agent("news", weather_env)
      │  │       │
      │  │       ▼  [same subprocess re-entry pattern]
      │  │  subprocess: python -m polyagent.cli run news --input-json <weather_env_json>
      │  │       │  news.handle(envelope, toolbox)
      │  │       │      └─ fetch_url("https://hacker-news.firebaseio.com/v0/topstories.json")
      │  │       │      └─ fetch_url(".../item/{id}.json") x3
      │  │       │      └─ outputs["news"] = {source, top_stories: [...]}
      │  │       │      └─ handoff.next_agent = null
      │  │       │  prints result JSON to stdout
      │  │       ▼
      │  │  subprocess_runner parses stdout → news_env
      │  │  producer sets news_env.trace_id = T1
      │  │
      │  └─ final_env.outputs["briefing"] = {
      │         "weather": weather_env.outputs["weather"],
      │         "news":    news_env.outputs["news"],
      │     }
      │     final_env.handoff.next_agent = None   [end of pipeline]
      │     log_event(T1, "producer", "pipeline_done", "ok")
      ▼
4. cli.py prints final_env.model_dump_json() to stdout
```

**Key point:** Each `toolbox.run_agent()` call is **not** an in-process function call — it re-invokes the full `polyagent.cli` module in a child subprocess. The child process runs through the full normalize → registry → handle → validate cycle independently, then returns its output as JSON on stdout.

`run_agent_subprocess` sets `PYTHONPATH` to include the `src/` directory of the installed package so child processes can import polyagent without a separate pip install. Uses `sys.executable` to spawn the same interpreter. Raises `RuntimeError` if `returncode != 0` or stdout is not valid Envelope JSON.

---

## Data Flow: OpenClaw Adapter

Request path for `polyagent openclaw-adapter --agent producer --input-file ./input.json`:

```
1. cli.py openclaw_adapter_cmd()
      ▼
2. openclaw_adapter.execute(agent, input_file, artifacts)
      │  reads input_file (or stdin if omitted)
      │  normalize_input(raw, source="openclaw") → Envelope
      │  log_event(trace_id, agent, "openclaw_adapter_input", "ok")
      │  cli_runtime.run_agent(agent, envelope)   [same runtime as CLI]
      │  appends any --artifact refs to env_out.artifacts
      │  log_event(trace_id, agent, "openclaw_adapter_output", status)
      ▼
3. prints env_out.model_dump_json() to stdout
```

The adapter is a thin shim — it normalizes OpenClaw-style inputs and delegates to the same `cli_runtime.run_agent()` used by the regular CLI.

---

## Error Flow

```
cli_runtime.run_agent()
      │
      ├─ [exception raised in handle()]
      │       └─ error_envelope(base_envelope,
      │               code="AGENT_RUNTIME_ERROR",
      │               message="Agent execution failed",
      │               details={"exception": str(exc), "agent": name})
      │          log_event(trace_id, agent, "agent_error", "error", error=str(exc))
      │          returns error Envelope (status="error", errors=[...])
      │
      └─ [subprocess runner fails or returns bad stdout]
              └─ run_agent_subprocess raises RuntimeError
                 caught by cli_runtime → same error_envelope path
```

Agents themselves catch internal errors and return an `error_envelope` directly:

| Agent | Error code | Trigger |
|---|---|---|
| `weather` | `WEATHER_FETCH_ERROR` | `fetch_url` fails or response is malformed |
| `news` | `NEWS_FETCH_ERROR` | `fetch_url` fails for ID list or any story item |

Error envelopes preserve the original `trace_id`, `run_id`, and `task` from the input envelope.

---

## Registry Lookup Sequence

`registry.load_agent(agent_name)` tries in this order:

1. **Built-in**: `importlib.import_module("polyagent.agents.<name>.agent")`
2. **Filesystem**: `./agents/<name>/agent.py` (relative to cwd)
3. **Not found**: raises `ValueError`

After loading the module, it asserts a callable `handle` attribute exists, else raises `TypeError`.

`registry.list_agents()` merges both sources and returns a sorted deduplicated list.

---

## Logging Events

All log events are emitted as single-line JSON to `stderr` via Python's `logging` module (logger name: `polyagent`).

| Stage | agent | event |
|---|---|---|
| Input received by runtime | `<agent>` | `input_received` |
| Before calling handle() | `<agent>` | `agent_start` |
| After handle() returns | `<agent>` | `agent_done` |
| Exception in handle() | `<agent>` | `agent_error` |
| Producer pipeline begin | `producer` | `pipeline_start` |
| Producer pipeline end | `producer` | `pipeline_done` |
| OpenClaw adapter in | `<agent>` | `openclaw_adapter_input` |
| OpenClaw adapter out | `<agent>` | `openclaw_adapter_output` |

All events include: `trace_id`, `agent`, `stage`, `status`, `timestamp`.

Logger name: `polyagent`. Handler: `StreamHandler(stderr)`.
Format: single-line compact JSON — `json.dumps(..., separators=(",", ":"))`.

---

## Toolbox Interface

Agents must only interact with capabilities through the `Toolbox` abstract interface. Never import tool implementations directly.

| Method | `ToolboxLocal` | `ToolboxMCP` |
|---|---|---|
| `fetch_url(url, timeout)` | `urllib.request.urlopen` | MCP `fetch_url` tool via stdio |
| `read_file(path)` | `Path.read_text()` | MCP `read_file` tool via stdio |
| `tts(text, out_path)` | writes text to file | MCP `tts` tool via stdio |
| `run_agent(name, envelope)` | spawns subprocess via `run_agent_subprocess` | MCP `run_agent_tool` via stdio |
| `call_llm(prompt, *, system, provider, model, max_tokens)` | delegates to `runtime.llm.call_llm` | MCP `call_llm` tool via stdio |

`ToolboxLocal` is wired with `runner=run_agent_subprocess` by `cli_runtime`.
`ToolboxMCP` spawns a fresh `mcp_server.py` subprocess per call via `asyncio.run()` + `stdio_client`.

### LLM Provider Details

| Provider   | Default model        | SDK package | Env var             |
|------------|----------------------|-------------|---------------------|
| anthropic  | claude-sonnet-4-6    | anthropic   | ANTHROPIC_API_KEY   |
| openai     | gpt-4o               | openai      | OPENAI_API_KEY      |
| ollama     | llama3               | (none—HTTP) | (none—localhost)    |

`call_llm()` raises `ImportError` if the required SDK is not installed.
Ollama connects to `http://localhost:11434/api/chat` with no authentication.

---

## Agent Contract

Every agent must expose exactly:

```python
def handle(envelope: Envelope, toolbox: Toolbox) -> Envelope:
    ...
```

- Must not import other agent modules directly.
- Must return an `Envelope` (will be re-validated by the runtime).
- Must use `toolbox.run_agent()` to invoke downstream agents.
- Must preserve `trace_id` if propagating envelopes to downstream agents (orchestrators only).
- Must set `status="error"` and populate `errors[]` on failure rather than raising.

---

## Test Strategy

All agent tests call `handle()` directly with a `MagicMock(spec=Toolbox)` — no real HTTP calls, no subprocess spawning.

| Test file | Agent under test | What is mocked |
|---|---|---|
| `test_weather.py` | `weather` | `toolbox.fetch_url` returns canned wttr.in JSON |
| `test_news.py` | `news` | `toolbox.fetch_url` returns canned HN JSON |
| `test_producer.py` | `producer` | `toolbox.run_agent` returns canned envelopes |
| `test_payloads.py` | envelope contract | no mocking needed |

---

## MCP Integration

### Overview

polyagent supports MCP (Model Context Protocol) in two directions:

- **Use Case A (Server):** `polyagent mcp-serve` exposes `weather`, `news`, and `briefing` as MCP
  tools consumable by Claude Desktop, Claude Code, or any MCP-compatible client.
- **Use Case B (Client):** `ToolboxMCP` routes all toolbox calls through an MCP stdio subprocess,
  so agents run unchanged while their capabilities travel through the MCP transport.

### MCP Tools (mcp_server.py)

| Tool | Description | Returns |
|---|---|---|
| `weather(city)` | Run weather agent for a city | Envelope JSON string |
| `news()` | Run news agent (top 3 HN stories) | Envelope JSON string |
| `briefing(city)` | Run full weather + news pipeline | Envelope JSON string |
| `fetch_url(url, timeout)` | Fetch content from a URL | Response body as string |
| `read_file(path)` | Read a local file | File contents as string |
| `tts(text, out_path)` | Write text to file (TTS stub) | JSON string `{type, ref, meta}` |
| `run_agent_tool(agent_name, envelope_json)` | Run any named agent | Envelope JSON string |
| `call_llm(prompt, system, provider, model, max_tokens)` | Call an LLM provider | Response text as string |

All tools return `str` — the universal MCP-safe type; callers deserialize if needed.

### Claude Desktop Configuration

Add to `~/.claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "polyagent": {
      "command": "polyagent",
      "args": ["mcp-serve"]
    }
  }
}
```

Requires `pip install 'polyagent[mcp]'` and `polyagent` on `PATH`.

### Use Case B Data Flow

```
weather agent → toolbox.fetch_url() → ToolboxMCP._call_tool()
  → asyncio.run(_call_tool_async())
    → stdio_client → mcp_server.py subprocess
      → fetch_url tool → urllib.request.urlopen
        → HTTP response
      ← str result
    ← result.content[0].text
  ← str
← str
```

Each `ToolboxMCP` tool call spawns a fresh `mcp_server.py` subprocess. This is acceptable because agents call tools sequentially, never in tight loops.

### Installation

```bash
pip install -e ".[dev,mcp]"
```

### Starting the Server

```bash
polyagent mcp-serve   # blocks on stdio, Ctrl-C to exit
```

---

## Spec-Driven Development

All new features follow this sequence:

1. **Spec first** — describe the feature's contract, data flow, and acceptance criteria in SPEC.md.
2. **Tests second** — write failing tests that encode the acceptance criteria.
3. **Code third** — implement until all tests pass.
4. **Docs last** — update README.md and CHANGELOG.md.

PRs that add behaviour without a matching SPEC.md section will be rejected in review.

---

## Development Workflow

### Install

```bash
pip install -e ".[dev,mcp]"
```

### Lint

```bash
ruff check src/ tests/           # lint
ruff format --check src/ tests/  # format check (CI gate)
ruff format src/ tests/          # auto-format
```

### Type check

```bash
mypy src/polyagent/
```

### Test

```bash
pytest -v
```

### Full pre-PR check (mirrors CI)

```bash
ruff check src/ tests/ && ruff format --check src/ tests/ && mypy src/polyagent/ && pytest -v
```

---

## Acceptance Criteria

- `polyagent new <name>` creates runnable files under `agents/<name>/`.
- `polyagent run <name> --input <json_or_text>` runs built-in or scaffolded agents.
- `polyagent list` discovers built-in + filesystem agents.
- `weather` fetches live weather from `wttr.in` and outputs `temp_c`, `feels_like_c`, `description`, `humidity`.
- `news` fetches top 3 stories from Hacker News API and outputs `title`, `url`, `score` per story.
- `producer` orchestrates `weather` then `news` via subprocess runner, preserving `trace_id`, and returns `outputs.briefing`.
- Each `toolbox.run_agent()` call re-invokes the full CLI pipeline in a child subprocess.
- Error envelopes preserve original `trace_id`, `run_id`, and `task`.
- All tests run without real network calls.
