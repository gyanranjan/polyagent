import json
from unittest.mock import MagicMock

from polyagent.agents.weather.agent import handle
from polyagent.runtime.payloads import normalize_input
from polyagent.runtime.toolbox import Toolbox

_MOCK_WTTR = {
    "current_condition": [
        {
            "temp_C": "15",
            "FeelsLikeC": "13",
            "weatherDesc": [{"value": "Partly cloudy"}],
            "humidity": "72",
        }
    ]
}


def _toolbox(response=None):
    tb = MagicMock(spec=Toolbox)
    tb.fetch_url.return_value = json.dumps(response or _MOCK_WTTR)
    return tb


def test_weather_returns_expected_fields():
    env = normalize_input({"task": "weather", "input": {"city": "London"}})
    result = handle(env, _toolbox())

    assert result.status == "ok"
    w = result.outputs["weather"]
    assert w["city"] == "London"
    assert w["temp_c"] == "15"
    assert w["feels_like_c"] == "13"
    assert w["description"] == "Partly cloudy"
    assert w["humidity"] == "72"


def test_weather_hands_off_to_news():
    env = normalize_input({"task": "weather", "input": {"city": "London"}})
    result = handle(env, _toolbox())

    assert result.handoff.next_agent == "news"


def test_weather_defaults_city_to_london():
    env = normalize_input({"task": "weather", "input": {}})
    tb = _toolbox()
    result = handle(env, tb)

    assert result.outputs["weather"]["city"] == "London"
    tb.fetch_url.assert_called_once_with("https://wttr.in/London?format=j1")


def test_weather_uses_city_from_input():
    env = normalize_input({"task": "weather", "input": {"city": "Tokyo"}})
    tb = _toolbox()
    handle(env, tb)

    tb.fetch_url.assert_called_once_with("https://wttr.in/Tokyo?format=j1")


def test_weather_returns_error_envelope_on_failure():
    env = normalize_input({"task": "weather", "input": {"city": "Nowhere"}})
    tb = MagicMock(spec=Toolbox)
    tb.fetch_url.side_effect = Exception("network timeout")

    result = handle(env, tb)

    assert result.status == "error"
    assert result.errors[0].code == "WEATHER_FETCH_ERROR"
    assert "network timeout" in result.errors[0].message
