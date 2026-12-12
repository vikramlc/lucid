"""Crawl every enabled source, merge sightings of the same work, and rank by buzz."""
from __future__ import annotations

import math
from datetime import datetime, timedelta

from .models import Candidate, now_utc
from .sources import SOURCES
from .sources import arxiv as arxiv_source
from .sources import github as github_source
from .store import load_state, save_radar

AI_CATEGORIES = {"cs.AI", "cs.LG", "cs.CL", "cs.CV", "cs.RO", "cs.MA", "cs.NE", "cs.IR", "stat.ML",
                 "cs.SD", "eess.AS", "eess.IV", "cs.HC", "cs.CR", "cs.SE", "cs.DC", "cs.AR"}


def score(c: Candidate, cfg: dict, today: datetime) -> float:
    """A simple, explainable buzz score. Tune the weights to taste."""
    s = c.signals
    value = (
        2.0 * math.log1p(s.get("hf_upvotes", 0))
        + 1.5 * math.log1p(s.get("hn_points", 0) / 5)
        + 3.0 * s.get("x_mentions", 0) + 0.5 * math.log1p(s.get("x_likes", 0) / 50)
        + 2.0 * s.get("bsky_mentions", 0) + 0.5 * math.log1p(s.get("bsky_likes", 0) / 20)
        + 1.5 * min(s.get("reddit_mentions", 0), 3) + 1.5 * math.log1p(s.get("reddit_points", 0) / 10)
        + 1.2 * math.log1p(s.get("gh_stars", 0) / 10)
        + 1.0 * math.log1p(s.get("yt_views", 0) / 5000)
        + (0.5 if c.code_url else 0)
    )
    text = f"{c.title} {c.summary}".lower()
    interests = cfg.get("interests") or {}
    if any(k.lower() in text for k in interests.get("keywords", [])):
        value += float(interests.get("boost", 1.5))
    # Gentle recency decay: a week-old paper keeps ~60% of its score.
    seen = c.first_seen or c.published
    if seen:
        age = max(0, (today.date() - datetime.fromisoformat(seen).date()).days)
        value *= math.exp(-age / 14)
    return round(value, 3)


def crawl(cfg: dict) -> list[Candidate]:
    today = now_utc()
    max_age = int(cfg["distill"].get("max_age_days", 21))
    since = today - timedelta(days=max_age)
    merged: dict[str, Candidate] = {}

    for name, module in SOURCES.items():
        scfg = (cfg.get("sources") or {}).get(name) or {}
        if not scfg.get("enabled"):
            continue
        try:
            found = module.fetch(scfg, since)
        except Exception as exc:  # one broken source must never stop the others
            print(f"  {name}: failed ({exc.__class__.__name__}: {exc})")
            continue
        print(f"  {name}: {len(found)} sightings")
        for c in found:
            if c.key in merged:
                merged[c.key].merge(c)
            else:
                merged[c.key] = c

    # Papers seen only on social media need their title/abstract/categories from arXiv.
    missing = [c.arxiv_id for c in merged.values() if c.arxiv_id and (not c.title or not c.categories)]
    if missing:
        meta = arxiv_source.lookup(missing)
        for pid, m in meta.items():
            merged[f"arxiv:{pid}"].merge(m)

    out = []
    for c in merged.values():
        if c.kind == "paper":
            if not c.title:
                continue
            if c.categories and not (set(c.categories) & AI_CATEGORIES):
                continue  # e.g. an astrophysics paper that went viral on HN
        c.first_seen = c.first_seen or c.published
        if c.first_seen and c.first_seen < since.date().isoformat():
            continue
        c.score = score(c, cfg, today)
        out.append(c)
    out.sort(key=lambda c: c.score, reverse=True)

    # Stars for the leading papers' code, then re-rank with them.
    gh = (cfg.get("sources") or {}).get("github") or {}
    if gh.get("enabled"):
        try:
            looked = github_source.enrich(out, gh)
            print(f"  github: looked up stars for {looked} repos")
        except Exception as exc:
            print(f"  github: star lookups failed ({exc.__class__.__name__}: {exc})")
        for c in out:
            c.score = score(c, cfg, today)
        out.sort(key=lambda c: c.score, reverse=True)
    return out


def run(cfg: dict) -> list[Candidate]:
    print("Crawling sources…")
    cands = crawl(cfg)
    state = load_state()
    print(f"  {len(cands)} unique items, {sum(c.key in state['done'] for c in cands)} already distilled")
    save_radar(cands[:300], now_utc().isoformat(timespec="minutes"))
    return cands


def pick(cands: list[Candidate], cfg: dict) -> list[Candidate]:
    """Which candidates to distill this run (respecting cost limits)."""
    state = load_state()
    d = cfg["distill"]
    todo = [c for c in cands if c.key not in state["done"] and c.key not in state["skipped"]]
    papers = [c for c in todo if c.kind == "paper" and c.score >= float(d.get("min_score", 1))]
    videos = [c for c in todo if c.kind == "video"]
    return papers[: int(d.get("max_papers_per_run", 6))] + videos[: int(d.get("max_videos_per_run", 1))]
