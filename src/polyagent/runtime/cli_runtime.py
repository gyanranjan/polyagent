from __future__ import annotations

from typing import Any

from polyagent import registry
from polyagent.runtime.logging import log_event
from polyagent.runtime.payloads import Envelope, error_envelope, normalize_input
from polyagent.runtime.subprocess_runner import run_agent_subprocess
from polyagent.runtime.toolbox import ToolboxLocal, ToolboxMCP


def run_agent(agent_name: str, payload: Any, toolbox_kind: str = "local") -> Envelope:
    envelope = normalize_input(payload, source="cli")
    log_event(envelope.trace_id, agent_name, "input_received", "ok")

    try:
        handle = registry.load_agent(agent_name)
        toolbox = (
            ToolboxLocal(runner=run_agent_subprocess)
            if toolbox_kind == "local"
            else ToolboxMCP()
        )
        log_event(envelope.trace_id, agent_name, "agent_start", "ok")
        result = handle(envelope, toolbox)
        out = Envelope.model_validate(result)
        log_event(out.trace_id, agent_name, "agent_done", out.status)
        return out
    except Exception as exc:
        log_event(envelope.trace_id, agent_name, "agent_error", "error", error=str(exc))
        return error_envelope(
            envelope,
            code="AGENT_RUNTIME_ERROR",
            message="Agent execution failed",
            details={"exception": str(exc), "agent": agent_name},
        )
