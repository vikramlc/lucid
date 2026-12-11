"""Shared data types and small helpers used across the pipeline."""
from __future__ import annotations

import re
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
ARTICLES = CONTENT / "articles"

USER_AGENT = "LucidResearchDigest/0.1 (+https://github.com/lucid-digest)"

ARXIV_ID = re.compile(r"(?:arxiv\.org/(?:abs|pdf|html)/|huggingface\.co/papers/|alphaxiv\.org/abs/|arxiv:)(\d{4}\.\d{4,5})", re.I)


def find_arxiv_ids(text: str) -> list[str]:
    """All arXiv ids mentioned in a URL or a blob of text, in order, without duplicates."""
    seen: list[str] = []
    for m in ARXIV_ID.finditer(text or ""):
        if m.group(1) not in seen:
            seen.append(m.group(1))
    return seen


def load_config() -> dict:
    return yaml.safe_load((ROOT / "config.yaml").read_text())


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso_date(value: str | datetime | None) -> str:
    """Normalise anything date-like to YYYY-MM-DD (UTC)."""
    if not value:
        return ""
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).date().isoformat()
    return str(value)[:10]


_session = requests.Session()
_session.headers["User-Agent"] = USER_AGENT


def http_get(url: str, *, params: dict | None = None, headers: dict | None = None,
             timeout: int = 30, retries: int = 2) -> requests.Response:
    """GET with a couple of polite retries on 429/5xx."""
    for attempt in range(retries + 1):
        resp = _session.get(url, params=params, headers=headers, timeout=timeout)
        if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries:
            time.sleep(3 * (attempt + 1))
            continue
        return resp
    return resp


@dataclass
class Mention:
    source: str          # "x" | "bluesky" | "hackernews" | "huggingface"
    who: str             # handle or site
    url: str
    text: str = ""
    date: str = ""
    weight: float = 1.0  # e.g. likes/points, used for buzz


@dataclass
class Candidate:
    """Something the crawler found that might become an article."""
    key: str                         # "arxiv:2612.11844" or "youtube:VIDEO_ID"
    kind: str                        # "paper" | "video"
    title: str = ""
    url: str = ""
    summary: str = ""
    authors: list[str] = field(default_factory=list)
    published: str = ""              # YYYY-MM-DD the work itself came out
    first_seen: str = ""             # YYYY-MM-DD we (or the crowd) first noticed it
    categories: list[str] = field(default_factory=list)
    code_url: str = ""
    channel: str = ""                # videos only
    signals: dict = field(default_factory=dict)   # hf_upvotes, hn_points, x_mentions, ...
    mentions: list[Mention] = field(default_factory=list)
    score: float = 0.0

    @property
    def arxiv_id(self) -> str | None:
        return self.key.split(":", 1)[1] if self.key.startswith("arxiv:") else None

    @property
    def video_id(self) -> str | None:
        return self.key.split(":", 1)[1] if self.key.startswith("youtube:") else None

    def merge(self, other: "Candidate") -> None:
        """Fold another sighting of the same work into this one."""
        for name in ("title", "url", "summary", "published", "code_url", "channel"):
            if not getattr(self, name) and getattr(other, name):
                setattr(self, name, getattr(other, name))
        if not self.authors and other.authors:
            self.authors = other.authors
        if other.first_seen and (not self.first_seen or other.first_seen < self.first_seen):
            self.first_seen = other.first_seen
        self.categories = sorted(set(self.categories) | set(other.categories))
        for k, v in other.signals.items():
            self.signals[k] = self.signals.get(k, 0) + v if k.endswith("mentions") else max(self.signals.get(k, 0), v)
        known = {m.url for m in self.mentions}
        self.mentions += [m for m in other.mentions if m.url not in known]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Candidate":
        d = dict(d)
        d["mentions"] = [Mention(**m) for m in d.get("mentions", [])]
        return cls(**d)
