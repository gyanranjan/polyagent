from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_serializer


class Artifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: str
    ref: str
    meta: Dict[str, Any] = Field(default_factory=dict)


class Handoff(BaseModel):
    model_config = ConfigDict(extra="forbid")

    next_agent: str | None = None
    reason: str = ""


class ErrorItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)


class Envelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: Literal["1.0"] = "1.0"
    run_id: str = Field(default_factory=lambda: str(uuid4()))
    trace_id: str = Field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = "unknown"
    task: str
    input: Dict[str, Any] = Field(default_factory=dict)
    artifacts: List[Artifact] = Field(default_factory=list)
    outputs: Dict[str, Any] = Field(default_factory=dict)
    handoff: Handoff = Field(default_factory=Handoff)
    status: Literal["ok", "error"] = "ok"
    errors: List[ErrorItem] = Field(default_factory=list)

    @field_serializer("timestamp")
    def serialize_timestamp(self, value: datetime) -> str:
        return value.isoformat()


def _wrap_raw_text(raw: str, source: str) -> Envelope:
    return Envelope(
        source=source,
        task="raw_input",
        input={"text": raw},
    )


def normalize_input(payload: Any, source: str = "cli") -> Envelope:
    if isinstance(payload, Envelope):
        return payload

    if isinstance(payload, str):
        text = payload.strip()
        if not text:
            return _wrap_raw_text("", source)
        try:
            return normalize_input(__import__("json").loads(text), source=source)
        except Exception:
            return _wrap_raw_text(payload, source)

    if isinstance(payload, dict):
        if "task" in payload and "run_id" not in payload:
            return Envelope(
                source=payload.get("source", source),
                task=payload["task"],
                input=payload.get("input", {}),
                outputs=payload.get("outputs", {}),
                artifacts=payload.get("artifacts", []),
            )
        return Envelope.model_validate(payload)

    raise TypeError(f"Unsupported input payload type: {type(payload)!r}")


def error_envelope(base: Envelope, code: str, message: str, details: Dict[str, Any] | None = None) -> Envelope:
    env = base.model_copy(deep=True)
    env.status = "error"
    env.errors.append(
        ErrorItem(code=code, message=message, details=details or {})
    )
    return env
