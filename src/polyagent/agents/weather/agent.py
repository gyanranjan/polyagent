import json

from polyagent.runtime.payloads import Envelope, error_envelope
from polyagent.runtime.toolbox import Toolbox

_WTTR_URL = "https://wttr.in/{city}?format=j1"


def handle(envelope: Envelope, toolbox: Toolbox) -> Envelope:
    city = envelope.input.get("city", "London")
    out = envelope.model_copy(deep=True)
    try:
        raw = toolbox.fetch_url(_WTTR_URL.format(city=city))
        data = json.loads(raw)
        current = data["current_condition"][0]
        out.outputs["weather"] = {
            "city": city,
            "temp_c": current["temp_C"],
            "feels_like_c": current["FeelsLikeC"],
            "description": current["weatherDesc"][0]["value"],
            "humidity": current["humidity"],
        }
        out.status = "ok"
        out.handoff.next_agent = "news"
        out.handoff.reason = "weather fetched, handing off to news agent"
    except Exception as exc:
        return error_envelope(out, "WEATHER_FETCH_ERROR", str(exc))
    return out
