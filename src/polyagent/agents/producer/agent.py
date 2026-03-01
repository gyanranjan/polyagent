from polyagent.runtime.logging import log_event
from polyagent.runtime.payloads import Envelope
from polyagent.runtime.toolbox import Toolbox


def handle(envelope: Envelope, toolbox: Toolbox) -> Envelope:
    log_event(envelope.trace_id, "producer", "pipeline_start", "ok")

    weather_input = envelope.model_copy(deep=True)
    weather_input.handoff.next_agent = "weather"
    weather_input.handoff.reason = "producer invokes weather agent"

    weather_env = toolbox.run_agent("weather", weather_input)
    weather_env.trace_id = envelope.trace_id

    news_input = weather_env.model_copy(deep=True)
    news_input.handoff.next_agent = "news"
    news_input.handoff.reason = "producer invokes news agent"

    news_env = toolbox.run_agent("news", news_input)
    news_env.trace_id = envelope.trace_id

    final_env = news_env.model_copy(deep=True)
    final_env.trace_id = envelope.trace_id
    final_env.outputs["briefing"] = {
        "weather": weather_env.outputs.get("weather", {}),
        "news": news_env.outputs.get("news", {}),
    }
    final_env.handoff.next_agent = None
    final_env.handoff.reason = "daily briefing complete"
    final_env.status = "ok"

    log_event(final_env.trace_id, "producer", "pipeline_done", final_env.status)
    return final_env
