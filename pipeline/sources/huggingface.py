"""Hugging Face Daily Papers: a community-curated, upvoted list of new AI papers."""
from __future__ import annotations

from datetime import datetime, timedelta

from ..models import Candidate, Mention, http_get, iso_date, now_utc

API = "https://huggingface.co/api/daily_papers"


def fetch(cfg: dict, since: datetime) -> list[Candidate]:
    out: list[Candidate] = []
    days = int(cfg.get("days", 3))
    today = now_utc().date()
    for back in range(days):
        day = (today - timedelta(days=back)).isoformat()
        resp = http_get(API, params={"date": day})
        if resp.status_code != 200:
            continue
        for item in resp.json():
            p = item.get("paper") or {}
            pid = p.get("id")
            if not pid:
                continue
            upvotes = int(p.get("upvotes") or 0)
            out.append(Candidate(
                key=f"arxiv:{pid}",
                kind="paper",
                title=(p.get("title") or item.get("title") or "").strip(),
                url=f"https://arxiv.org/abs/{pid}",
                summary=(p.get("summary") or "").strip(),
                authors=[a.get("name", "") for a in p.get("authors", []) if a.get("name")],
                published=iso_date(p.get("publishedAt")),
                first_seen=iso_date(p.get("submittedOnDailyAt") or item.get("publishedAt")) or day,
                code_url=p.get("githubRepo") or "",
                signals={"hf_upvotes": upvotes, "hf_comments": int(item.get("numComments") or 0),
                         **({"gh_stars": int(p["githubStars"])} if p.get("githubRepo") and p.get("githubStars") else {})},
                mentions=[Mention(source="huggingface", who="Hugging Face Daily Papers",
                                  url=f"https://huggingface.co/papers/{pid}",
                                  text=f"{upvotes} upvotes", date=day, weight=upvotes)],
            ))
    return out
