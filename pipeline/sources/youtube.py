"""YouTube: new videos from AI channels (via each channel's public RSS feed).

Transcripts are fetched at distill time (see fulltext.py). YouTube often blocks
transcript requests from cloud IPs (e.g. GitHub Actions); if that happens, run the
video step locally or configure a proxy (see README).
"""
from __future__ import annotations

from datetime import datetime, timedelta

import feedparser

from ..models import Candidate, http_get, iso_date, now_utc

FEED = "https://www.youtube.com/feeds/videos.xml"


def fetch(cfg: dict, since: datetime) -> list[Candidate]:
    out: list[Candidate] = []
    own = now_utc() - timedelta(days=int(cfg.get("days", 7)))
    cutoff = iso_date(max(since, own))
    for ch in cfg.get("channels") or []:
        resp = http_get(FEED, params={"channel_id": ch["id"]})
        if resp.status_code != 200:
            continue
        for e in feedparser.parse(resp.text).entries:
            vid = e.get("yt_videoid")
            date = iso_date(e.get("published"))
            if not vid or date < cutoff or "/shorts/" in e.get("link", ""):
                continue
            views = int((e.get("media_statistics") or {}).get("views") or 0)
            out.append(Candidate(
                key=f"youtube:{vid}", kind="video",
                title=e.get("title", ""), url=f"https://www.youtube.com/watch?v={vid}",
                summary=(e.get("summary") or "")[:1500],
                authors=[ch["name"]], channel=ch["name"],
                published=date, first_seen=date,
                signals={"yt_views": views},
            ))
    return out
