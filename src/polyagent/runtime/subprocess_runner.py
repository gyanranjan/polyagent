from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from polyagent.runtime.payloads import Envelope


def run_agent_subprocess(agent_name: str, envelope: Envelope) -> Envelope:
    src_dir = Path(__file__).resolve().parents[2]
    env = os.environ.copy()
    existing_pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{src_dir}:{existing_pythonpath}" if existing_pythonpath else str(src_dir)

    cmd = [
        sys.executable,
        "-m",
        "polyagent.cli",
        "run",
        agent_name,
        "--input-json",
        envelope.model_dump_json(),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, check=False)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Subprocess run failed for agent={agent_name}: returncode={proc.returncode} stderr={proc.stderr.strip()}"
        )

    stdout = proc.stdout.strip()
    if not stdout:
        raise RuntimeError(f"No stdout returned from agent subprocess: {agent_name}")

    try:
        return Envelope.model_validate_json(stdout)
    except Exception as exc:
        raise RuntimeError(
            f"Invalid envelope JSON from subprocess agent={agent_name}: {stdout}"
        ) from exc
