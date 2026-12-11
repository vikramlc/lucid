"""X (Twitter): papers shared by well-known AI researchers.

X's API is paid. Set X_BEARER_TOKEN (from developer.x.com) to turn this on; without
it the source is skipped quietly and the other sources still run.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from ..models import Candidate, Mention, find_arxiv_ids, http_get, iso_date

API = "https://api.x.com/2/tweets/search/recent"
LINK_FILTER = "(url:arxiv.org OR url:huggingface.co/papers OR url:alphaxiv.org)"
MAX_QUERY = 512


def _queries(handles: list[str]) -> list[str]:
    """Pack 'from:' clauses into as few queries as the length limit allows."""
    queries, group = [], []
    for h in handles:
        trial = group + [f"from:{h}"]
        q = f"({' OR '.join(trial)}) {LINK_FILTER} -is:retweet"
        if len(q) > MAX_QUERY and group:
            queries.append(f"({' OR '.join(group)}) {LINK_FILTER} -is:retweet")
            group = [f"from:{h}"]
        else:
            group = trial
    if group:
        queries.append(f"({' OR '.join(group)}) {LINK_FILTER} -is:retweet")
    return queries


def fetch(cfg: dict, since: datetime) -> list[Candidate]:
    token = os.environ.get("X_BEARER_TOKEN")
    handles = cfg.get("handles") or []
    if not token or not handles:
        print("  x: skipped (set X_BEARER_TOKEN to enable)")
        return []
    start = (datetime.now(timezone.utc) - timedelta(days=min(int(cfg.get("days", 4)), 7)))
    out: list[Candidate] = []
    for q in _queries(handles):
        resp = http_get(API, headers={"Authorization": f"Bearer {token}"}, params={
            "query": q, "max_results": 100,
            "start_time": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tweet.fields": "created_at,public_metrics,entities",
            "expansions": "author_id", "user.fields": "username",
        })
        if resp.status_code != 200:
            print(f"  x: HTTP {resp.status_code}: {resp.text[:160]}")
            continue
        data = resp.json()
        users = {u["id"]: u["username"] for u in data.get("includes", {}).get("users", [])}
        for t in data.get("data", []):
            urls = " ".join(u.get("expanded_url", "") for u in t.get("entities", {}).get("urls", []))
            likes = (t.get("public_metrics") or {}).get("like_count", 0)
            who = users.get(t.get("author_id"), "?")
            for pid in find_arxiv_ids(urls + " " + t.get("text", "")):
                out.append(Candidate(
                    key=f"arxiv:{pid}", kind="paper", first_seen=iso_date(t.get("created_at")),
                    signals={"x_mentions": 1, "x_likes": likes},
                    mentions=[Mention(source="x", who=f"@{who}", url=f"https://x.com/{who}/status/{t['id']}",
                                      text=t.get("text", "")[:280], date=iso_date(t.get("created_at")),
                                      weight=likes)],
                ))
    return out
