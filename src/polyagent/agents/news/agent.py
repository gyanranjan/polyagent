import json

from polyagent.runtime.payloads import Envelope, error_envelope
from polyagent.runtime.toolbox import Toolbox

_HN_TOP_URL = "https://hacker-news.firebaseio.com/v0/topstories.json"
_HN_ITEM_URL = "https://hacker-news.firebaseio.com/v0/item/{id}.json"
_TOP_N = 3


def handle(envelope: Envelope, toolbox: Toolbox) -> Envelope:
    out = envelope.model_copy(deep=True)
    try:
        raw_ids = toolbox.fetch_url(_HN_TOP_URL)
        top_ids = json.loads(raw_ids)[:_TOP_N]
        stories = []
        for story_id in top_ids:
            raw = toolbox.fetch_url(_HN_ITEM_URL.format(id=story_id))
            item = json.loads(raw)
            stories.append(
                {
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "score": item.get("score", 0),
                }
            )
        out.outputs["news"] = {
            "source": "Hacker News",
            "top_stories": stories,
        }
        out.status = "ok"
        out.handoff.next_agent = None
        out.handoff.reason = "news fetched, pipeline complete"
    except Exception as exc:
        return error_envelope(out, "NEWS_FETCH_ERROR", str(exc))
    return out
