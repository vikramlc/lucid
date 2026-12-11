"""Bluesky: free, public API. Many AI researchers share papers here."""
from __future__ import annotations

from datetime import datetime, timedelta

from ..models import Candidate, Mention, find_arxiv_ids, http_get, iso_date, now_utc

API = "https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed"


def _links(record: dict) -> str:
    parts = [record.get("text", "")]
    for facet in record.get("facets", []) or []:
        for feat in facet.get("features", []):
            parts.append(feat.get("uri", ""))
    embed = record.get("embed") or {}
    parts.append((embed.get("external") or {}).get("uri", ""))
    return " ".join(parts)


def fetch(cfg: dict, since: datetime) -> list[Candidate]:
    out: list[Candidate] = []
    own = now_utc() - timedelta(days=int(cfg.get("days", 7)))
    cutoff = iso_date(max(since, own))
    for handle in cfg.get("handles") or []:
        resp = http_get(API, params={"actor": handle, "limit": 50, "filter": "posts_no_replies"})
        if resp.status_code != 200:
            continue
        for item in resp.json().get("feed", []):
            post = item.get("post", {})
            record = post.get("record", {})
            date = iso_date(record.get("createdAt"))
            if date < cutoff or "reason" in item:      # skip old posts and reposts
                continue
            likes = int(post.get("likeCount") or 0)
            rkey = post.get("uri", "").rsplit("/", 1)[-1]
            for pid in find_arxiv_ids(_links(record)):
                out.append(Candidate(
                    key=f"arxiv:{pid}", kind="paper", first_seen=date,
                    signals={"bsky_mentions": 1, "bsky_likes": likes},
                    mentions=[Mention(source="bluesky", who=f"@{handle}",
                                      url=f"https://bsky.app/profile/{handle}/post/{rkey}",
                                      text=record.get("text", "")[:280], date=date, weight=likes)],
                ))
    return out
