from unittest.mock import MagicMock

from polyagent.agents.producer.agent import handle
from polyagent.runtime.payloads import normalize_input
from polyagent.runtime.toolbox import Toolbox

_WEATHER_OUTPUT = {
    "city": "London",
    "temp_c": "15",
    "feels_like_c": "13",
    "description": "Partly cloudy",
    "humidity": "72",
}
_NEWS_OUTPUT = {
    "source": "Hacker News",
    "top_stories": [
        {"title": "Cool tech story", "url": "https://example.com", "score": 300}
    ],
}


def _mock_run_agent(name, envelope):
    out = envelope.model_copy(deep=True)
    if name == "weather":
        out.outputs["weather"] = _WEATHER_OUTPUT
        out.status = "ok"
        out.handoff.next_agent = "news"
    elif name == "news":
        out.outputs["news"] = _NEWS_OUTPUT
        out.status = "ok"
        out.handoff.next_agent = None
    else:
        raise ValueError(f"Unknown agent: {name}")
    return out


def _toolbox():
    tb = MagicMock(spec=Toolbox)
    tb.run_agent.side_effect = _mock_run_agent
    return tb


def test_producer_combines_weather_and_news():
    env = normalize_input({"task": "briefing", "input": {"city": "London"}})
    result = handle(env, _toolbox())

    assert result.status == "ok"
    assert "briefing" in result.outputs
    assert result.outputs["briefing"]["weather"]["city"] == "London"
    assert result.outputs["briefing"]["news"]["source"] == "Hacker News"


def test_producer_calls_weather_then_news_in_order():
    env = normalize_input({"task": "briefing", "input": {"city": "London"}})
    tb = _toolbox()
    handle(env, tb)

    calls = [c.args[0] for c in tb.run_agent.call_args_list]
    assert calls == ["weather", "news"]


def test_producer_preserves_trace_id():
    env = normalize_input({"task": "briefing", "input": {"city": "London"}})
    original_trace = env.trace_id
    result = handle(env, _toolbox())

    assert result.trace_id == original_trace


def test_producer_terminal_handoff():
    env = normalize_input({"task": "briefing", "input": {"city": "London"}})
    result = handle(env, _toolbox())

    assert result.handoff.next_agent is None
    assert "complete" in result.handoff.reason
