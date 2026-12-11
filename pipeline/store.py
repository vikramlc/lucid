"""Reading and writing the content/ folder: articles, the radar, and pipeline state."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from .models import ARTICLES, CONTENT, Candidate

STATE = CONTENT / "state.json"
RADAR = CONTENT / "radar.json"


def _read(path: Path, default):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def slugify(text: str, max_len: int = 70) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    if len(text) > max_len:
        text = text[:max_len + 1].rsplit("-", 1)[0]  # cut at a word boundary
    return text.strip("-") or "article"


# --- state: which candidates are done / skipped -------------------------------------------

def load_state() -> dict:
    state = _read(STATE, {})
    state.setdefault("done", {})       # key -> slug
    state.setdefault("skipped", {})    # key -> reason
    return state


def save_state(state: dict) -> None:
    _write(STATE, state)


# --- radar: the latest ranked crawl ------------------------------------------------------

def save_radar(cands: list[Candidate], crawled_at: str) -> None:
    _write(RADAR, {"crawled_at": crawled_at, "items": [c.to_dict() for c in cands]})


def load_radar() -> tuple[str, list[Candidate]]:
    data = _read(RADAR, {"crawled_at": "", "items": []})
    return data["crawled_at"], [Candidate.from_dict(d) for d in data["items"]]


# --- articles ----------------------------------------------------------------------------

def save_article(article: dict) -> Path:
    path = ARTICLES / f"{article['slug']}.json"
    _write(path, article)
    return path


def load_articles() -> list[dict]:
    out = []
    for p in sorted(ARTICLES.glob("*.json")):
        data = _read(p, None)
        if data and data.get("slug"):
            out.append(data)
    return out


def unique_slug(headline: str, date: str) -> str:
    base = f"{date}-{slugify(headline, 60)}"
    slug, n = base, 2
    while (ARTICLES / f"{slug}.json").exists():
        slug, n = f"{base}-{n}", n + 1
    return slug
