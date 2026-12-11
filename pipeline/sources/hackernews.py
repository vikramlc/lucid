"""Hacker News (via the free Algolia API): arXiv papers that reached the front pages."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..models import Candidate, Mention, find_arxiv_ids, http_get, iso_date

API = "https://hn.algolia.com/api/v1/search_by_date"


def fetch(cfg: dict, since: datetime) -> list[Candidate]:
    days = int(cfg.get("days", 4))
    start = int((datetime.now(timezone.utc) - timedelta(days=days)).timestamp())
    min_points = int(cfg.get("min_points", 25))
    out: list[Candidate] = []
    for query in ("arxiv.org", "huggingface.co/papers"):
        resp = http_get(API, params={
            "query": query, "tags": "story", "hitsPerPage": 100,
            "numericFilters": f"created_at_i>{start},points>={min_points}",
        })
        if resp.status_code != 200:
            continue
        for hit in resp.json().get("hits", []):
            for pid in find_arxiv_ids(hit.get("url") or ""):
                points = int(hit.get("points") or 0)
                out.append(Candidate(
                    key=f"arxiv:{pid}", kind="paper",
                    first_seen=iso_date(hit.get("created_at")),
                    signals={"hn_points": points, "hn_comments": int(hit.get("num_comments") or 0)},
                    mentions=[Mention(source="hackernews", who="Hacker News",
                                      url=f"https://news.ycombinator.com/item?id={hit['objectID']}",
                                      text=hit.get("title") or "", date=iso_date(hit.get("created_at")),
                                      weight=points)],
                ))
    return out
