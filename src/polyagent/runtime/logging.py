from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any


_LOGGER = logging.getLogger("polyagent")
if not _LOGGER.handlers:
    handler = logging.StreamHandler()
    _LOGGER.addHandler(handler)
    _LOGGER.setLevel(logging.INFO)


def log_event(trace_id: str, agent: str, stage: str, status: str, **extra: Any) -> None:
    payload = {
        "trace_id": trace_id,
        "agent": agent,
        "stage": stage,
        "status": status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    payload.update(extra)
    _LOGGER.info(json.dumps(payload, separators=(",", ":")))
