import json
from unittest.mock import MagicMock

from polyagent.agents.news.agent import handle
from polyagent.runtime.payloads import normalize_input
from polyagent.runtime.toolbox import Toolbox

_MOCK_IDS = [101, 202, 303, 404]
_MOCK_STORY = {
    "title": "Some interesting tech story",
    "url": "https://example.com/story",
    "score": 420,
}


def _side_effect(url, timeout=5.0):
    if "topstories" in url:
        return json.dumps(_MOCK_IDS)
    return json.dumps(_MOCK_STORY)


def _toolbox():
    tb = MagicMock(spec=Toolbox)
    tb.fetch_url.side_effect = _side_effect
    return tb


def test_news_returns_top_3_stories():
    env = normalize_input({"task": "news", "input": {}})
    result = handle(env, _toolbox())

    assert result.status == "ok"
    stories = result.outputs["news"]["top_stories"]
    assert len(stories) == 3


def test_news_story_has_expected_fields():
    env = normalize_input({"task": "news", "input": {}})
    result = handle(env, _toolbox())

    story = result.outputs["news"]["top_stories"][0]
    assert story["title"] == "Some interesting tech story"
    assert story["url"] == "https://example.com/story"
    assert story["score"] == 420


def test_news_source_is_hacker_news():
    env = normalize_input({"task": "news", "input": {}})
    result = handle(env, _toolbox())

    assert result.outputs["news"]["source"] == "Hacker News"


def test_news_is_terminal_agent():
    env = normalize_input({"task": "news", "input": {}})
    result = handle(env, _toolbox())

    assert result.handoff.next_agent is None


def test_news_returns_error_envelope_on_failure():
    env = normalize_input({"task": "news", "input": {}})
    tb = MagicMock(spec=Toolbox)
    tb.fetch_url.side_effect = Exception("connection refused")

    result = handle(env, tb)

    assert result.status == "error"
    assert result.errors[0].code == "NEWS_FETCH_ERROR"
    assert "connection refused" in result.errors[0].message
