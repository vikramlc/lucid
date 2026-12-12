"""arXiv: the raw firehose of new papers, plus metadata lookups by id."""
from __future__ import annotations

import re
import time
from datetime import datetime

import feedparser

from ..models import Candidate, http_get, iso_date

API = "https://export.arxiv.org/api/query"
GITHUB_LINK = re.compile(r"https?://github\.com/[\w.-]+/[\w.-]+")


def _entry_to_candidate(e) -> Candidate | None:
    raw_id = e.get("id", "").rsplit("/abs/", 1)[-1]
    pid = raw_id.split("v")[0] if "v" in raw_id else raw_id
    if not pid or not e.get("title"):
        return None
    cats = [t["term"] for t in e.get("tags", []) if "term" in t]
    primary = (e.get("arxiv_primary_category") or {}).get("term")
    if primary and primary in cats:
        cats.remove(primary)
        cats.insert(0, primary)
    code = next((l["href"] for l in e.get("links", []) if "github.com" in l.get("href", "")), "")
    if not code and (m := GITHUB_LINK.search(e.get("summary", ""))):
        code = m.group(0).rstrip(".")
    return Candidate(
        key=f"arxiv:{pid}",
        kind="paper",
        title=" ".join(e.title.split()),
        url=f"https://arxiv.org/abs/{pid}",
        summary=" ".join(e.get("summary", "").split()),
        authors=[a.get("name", "") for a in e.get("authors", [])],
        published=iso_date(e.get("published")),
        first_seen=iso_date(e.get("published")),
        categories=cats,
        code_url=code,
    )


def fetch(cfg: dict, since: datetime) -> list[Candidate]:
    cats = cfg.get("categories") or ["cs.AI"]
    query = " OR ".join(f"cat:{c}" for c in cats)
    resp = http_get(API, params={
        "search_query": query, "sortBy": "submittedDate", "sortOrder": "descending",
        "max_results": int(cfg.get("max_results", 200)),
    }, timeout=60)
    if resp.status_code != 200:
        return []
    feed = feedparser.parse(resp.text)
    out = [c for c in (_entry_to_candidate(e) for e in feed.entries) if c]
    return [c for c in out if c.published >= iso_date(since)]


def lookup(ids: list[str]) -> dict[str, Candidate]:
    """Metadata for specific arXiv ids (batched, rate-limited as arXiv asks)."""
    found: dict[str, Candidate] = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        resp = http_get(API, params={"id_list": ",".join(chunk), "max_results": len(chunk)}, timeout=60)
        if resp.status_code == 200:
            for e in feedparser.parse(resp.text).entries:
                c = _entry_to_candidate(e)
                if c:
                    found[c.arxiv_id] = c
        if i + 50 < len(ids):
            time.sleep(3)
    return found
