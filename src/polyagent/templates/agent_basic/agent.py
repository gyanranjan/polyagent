from polyagent.runtime.payloads import Envelope
from polyagent.runtime.toolbox import Toolbox


def handle(envelope: Envelope, toolbox: Toolbox) -> Envelope:
    out = envelope.model_copy(deep=True)
    out.outputs["message"] = "hello from {{agent_name}}"
    out.handoff.next_agent = None
    out.handoff.reason = "completed"
    return out
