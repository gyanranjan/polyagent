# Changelog

All notable changes are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [Unreleased]

### Added
- MCP Integration: `polyagent mcp-serve` exposes agents as MCP tools (Use Case A)
- `ToolboxMCP` wired with a real MCP stdio client (Use Case B)
- `mcp = ["mcp>=1.0,<2.0"]` optional dependency
- 14 tests in `tests/test_mcp_server.py` covering all 8 MCP tools
- ruff (lint + format) and mypy (type-checking) in dev toolchain
- GitHub Actions CI: lint → type-check → test on every push and PR
- `CHANGELOG.md` (this file)

### Changed
- `docs/SPEC.md`: added LLM provider details, logging internals, subprocess runner
  behaviour, MCP Integration section, Spec-Driven Development section, Development
  Workflow section
- `README.md`: added MCP Integration section, development workflow, updated layout
  and replaceability description to reflect ToolboxMCP implementation

## [0.1.0] — 2025-01-01

### Added
- Initial framework: A2A Envelope v1.0, Registry, ToolboxLocal, CLI
- Built-in agents: weather, news, producer
- LLM gateway: anthropic, openai, ollama
- OpenClaw adapter
- Full test suite (31 tests, zero real HTTP calls)
