from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List

from polyagent.runtime.cli_runtime import run_agent
from polyagent.runtime.logging import log_event
from polyagent.runtime.payloads import Artifact, normalize_input


def execute(agent_name: str, input_file: str | None = None, artifacts: List[str] | None = None) -> str:
    raw = Path(input_file).read_text(encoding="utf-8") if input_file else sys.stdin.read()
    payload = raw if raw.strip() else '{"task":"openclaw_adapter","input":{}}'

    env_in = normalize_input(payload, source="openclaw")
    log_event(env_in.trace_id, agent_name, "openclaw_adapter_input", "ok")

    env_out = run_agent(agent_name, env_in)

    for ref in artifacts or []:
        env_out.artifacts.append(
            Artifact(type="external-ref", ref=ref, meta={"source": "openclaw_adapter"})
        )

    output = env_out.model_dump_json()
    log_event(env_out.trace_id, agent_name, "openclaw_adapter_output", env_out.status)
    return output


def main() -> None:
    # Minimal argparse fallback for direct module execution.
    import argparse

    parser = argparse.ArgumentParser(description="OpenClaw thin adapter runtime")
    parser.add_argument("--agent", required=True)
    parser.add_argument("--input-file", default=None)
    parser.add_argument("--artifact", action="append", default=[])
    args = parser.parse_args()

    sys.stdout.write(execute(args.agent, args.input_file, args.artifact))


if __name__ == "__main__":
    main()
