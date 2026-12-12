"""Reddit: arXiv papers being discussed in AI subreddits this week.

Reddit blocks most anonymous traffic, so this source has two modes:

- With REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET set (a free "script" app made at
  https://www.reddit.com/prefs/apps): the official API, with upvote counts.
- Without them: each subreddit's public "top this week" RSS feed. Feeds carry no
  upvote counts, so every appearance counts as one mention. Reddit often refuses
  these feeds from cloud servers such as GitHub Actions; the source is then skipped.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone

import feedparser
import requests

from ..models import USER_AGENT, Candidate, Mention, find_arxiv_ids, http_get, iso_date

TOKEN_URL = "https://www.reddit.com/api/v1/access_token"


def _token() -> str | None:
    cid, secret = os.environ.get("REDDIT_CLIENT_ID"), os.environ.get("REDDIT_CLIENT_SECRET")
    if not (cid and secret):
        return None
    resp = requests.post(TOKEN_URL, auth=(cid, secret), data={"grant_type": "client_credentials"},
                         headers={"User-Agent": USER_AGENT}, timeout=30)
    if resp.status_code != 200 or "access_token" not in resp.json():
        raise RuntimeError(f"Reddit sign-in failed ({resp.status_code}). Check REDDIT_CLIENT_ID/SECRET")
    return resp.json()["access_token"]


def _candidate(pid: str, sub: str, url: str, title: str, date: str, points: int | None,
               comments: int = 0) -> Candidate:
    signals = {"reddit_mentions": 1}
    if points is not None:
        signals.update(reddit_points=points, reddit_comments=comments)
    text = f"{title} ({points:,} upvotes)" if points is not None else title
    return Candidate(key=f"arxiv:{pid}", kind="paper", first_seen=date, signals=signals,
                     mentions=[Mention(source="reddit", who=f"r/{sub}", url=url, text=text,
                                       date=date, weight=points if points is not None else 1)])


def _via_api(token: str, subs: list[str], cutoff: datetime, min_points: int) -> list[Candidate]:
    out: list[Candidate] = []
    headers = {"Authorization": f"bearer {token}"}
    for sub in subs:
        resp = http_get(f"https://oauth.reddit.com/r/{sub}/top", headers=headers,
                        params={"t": "week", "limit": 100, "raw_json": 1})
        if resp.status_code != 200:
            print(f"  reddit: r/{sub} returned {resp.status_code}")
            continue
        for child in resp.json().get("data", {}).get("children", []):
            p = child.get("data", {})
            created = datetime.fromtimestamp(p.get("created_utc", 0), timezone.utc)
            points = int(p.get("score") or 0)
            if created < cutoff or points < min_points:
                continue
            for pid in find_arxiv_ids(f"{p.get('url', '')} {p.get('selftext', '')}")[:2]:
                out.append(_candidate(pid, sub, f"https://www.reddit.com{p.get('permalink', '')}",
                                      p.get("title", ""), iso_date(created), points,
                                      int(p.get("num_comments") or 0)))
    return out


def _via_rss(subs: list[str], cutoff: datetime) -> list[Candidate]:
    out: list[Candidate] = []
    for i, sub in enumerate(subs):
        if i:
            time.sleep(2)  # Reddit rate-limits feed readers hard
        resp = http_get(f"https://www.reddit.com/r/{sub}/top/.rss",
                        params={"t": "week", "limit": 100}, retries=0)
        if resp.status_code in (403, 429):
            print(f"  reddit: feeds refused ({resp.status_code}); set REDDIT_CLIENT_ID/SECRET to use the API")
            break
        if resp.status_code != 200:
            continue
        for e in feedparser.parse(resp.text).entries:
            date = iso_date(e.get("published") or e.get("updated"))
            if date and date < cutoff.date().isoformat():
                continue
            body = " ".join(c.get("value", "") for c in e.get("content", [])) + " " + e.get("summary", "")
            for pid in find_arxiv_ids(body)[:2]:
                out.append(_candidate(pid, sub, e.get("link", ""), e.get("title", ""), date, None))
    return out


def fetch(cfg: dict, since: datetime) -> list[Candidate]:
    subs = cfg.get("subreddits") or ["MachineLearning"]
    cutoff = max(since, datetime.now(timezone.utc) - timedelta(days=int(cfg.get("days", 7))))
    token = _token()
    if token:
        return _via_api(token, subs, cutoff, int(cfg.get("min_points", 20)))
    return _via_rss(subs, cutoff)
