import pytest
from pydantic import ValidationError

from polyagent.runtime.payloads import Envelope, normalize_input


def test_normalize_raw_text_wraps_into_envelope() -> None:
    env = normalize_input("hello world", source="cli")
    assert env.contract_version == "1.0"
    assert env.task == "raw_input"
    assert env.input["text"] == "hello world"


def test_strict_validation_rejects_extra_fields() -> None:
    bad = {
        "task": "demo",
        "source": "test",
        "extra": "not-allowed",
    }
    with pytest.raises(ValidationError):
        Envelope.model_validate(bad)
