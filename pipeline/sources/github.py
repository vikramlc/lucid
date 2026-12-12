"""GitHub: stars on a paper's code, and brand-new repos that are taking off.

Two jobs:
1. fetch(): find repos created in the last couple of weeks whose README links an
   arXiv paper, most-starred first. A repo that links one paper from around the time
   it was created is almost always that paper's official code, so its stars are a
   good measure of how much builders care about the paper.
2. enrich(): look up star counts for papers whose code link points at GitHub but
   whose stars we don't know yet (Hugging Face already supplies most of them).

Works without a token (GitHub allows 60 lookups an hour and 10 searches a minute).
Set GITHUB_TOKEN for higher limits; GitHub Actions provides one automatically.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timedelta

from ..models import Candidate, Mention, find_arxiv_ids, http_get, iso_date

API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
REPO_URL = re.compile(r"github\.com/([\w.-]+)/([\w.-]+)", re.I)


def _headers() -> dict:
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _month_index(yyyy_mm: str) -> int:
    year, month = int(yyyy_mm[:4]), int(yyyy_mm[5:7])
    return year * 12 + month


def _paper_month(arxiv_id: str) -> int:
    """arXiv ids start with YYMM: 2612.01234 was submitted in December 2026."""
    return (2000 + int(arxiv_id[:2])) * 12 + int(arxiv_id[2:4])


def _fits(arxiv_id: str, repo_created: str, before: int = 4, after: int = 1) -> bool:
    """Was the paper submitted around the time the repo was created?"""
    gap = _paper_month(arxiv_id) - _month_index(repo_created)
    return -before <= gap <= after


def _readme(full_name: str) -> str:
    for name in ("README.md", "readme.md", "README.rst", "README"):
        resp = http_get(f"{RAW}/{full_name}/HEAD/{name}", retries=0, timeout=20)
        if resp.status_code == 200:
            return resp.text[:200_000]
    if os.environ.get("GITHUB_TOKEN"):  # the API finds any README name but costs a lookup
        resp = http_get(f"{API}/repos/{full_name}/readme",
                        headers={**_headers(), "Accept": "application/vnd.github.raw"}, retries=0)
        if resp.status_code == 200:
            return resp.text[:200_000]
    return ""


def fetch(cfg: dict, since: datetime) -> list[Candidate]:
    days = int(cfg.get("days", 14))
    created = max(since, datetime.now(since.tzinfo) - timedelta(days=days)).date().isoformat()
    query = f"arxiv.org in:readme created:>={created} stars:>={int(cfg.get('min_stars', 20))} fork:false"
    resp = http_get(f"{API}/search/repositories", headers=_headers(), params={
        "q": query, "sort": "stars", "order": "desc", "per_page": min(int(cfg.get("max_repos", 40)), 100),
    })
    if resp.status_code != 200:
        raise RuntimeError(f"GitHub search returned {resp.status_code}: {resp.text[:120]}")

    out: list[Candidate] = []
    for repo in resp.json().get("items", []):
        name = repo["full_name"]
        if "awesome" in name.lower():
            continue  # reading lists link dozens of papers
        made = iso_date(repo.get("created_at"))
        linked = find_arxiv_ids(_readme(name))
        if len(linked) > 3:
            continue  # a list, survey or engine that builds on many papers: no single one is "its" paper
        ids = [pid for pid in linked if _fits(pid, made)]
        if not ids:
            continue  # no paper from around the time the repo was made
        stars = int(repo.get("stargazers_count") or 0)
        desc = (repo.get("description") or "").strip()
        out.append(Candidate(
            key=f"arxiv:{ids[0]}", kind="paper", first_seen=made, code_url=repo["html_url"],
            signals={"gh_stars": stars},
            mentions=[Mention(source="github", who=name, url=repo["html_url"],
                              text=f"{stars:,} stars" + (f": {desc}" if desc else ""),
                              date=made, weight=stars)],
        ))
    return out


def enrich(cands: list[Candidate], cfg: dict) -> int:
    """Fill in GitHub stars for the top papers whose code we know but whose stars we don't.

    Returns how many were looked up. Stars on a repo much older than the paper (a big
    framework the paper merely uses) are ignored, since they say nothing about the paper.
    """
    todo = [c for c in cands if c.arxiv_id and "gh_stars" not in c.signals
            and REPO_URL.search(c.code_url or "")][: int(cfg.get("max_lookups", 30))]
    done = 0
    for c in todo:
        owner, repo = REPO_URL.search(c.code_url).groups()
        repo = re.sub(r"\.git$", "", repo.rstrip("."))
        resp = http_get(f"{API}/repos/{owner}/{repo}", headers=_headers(), retries=0)
        if resp.status_code == 403 or resp.status_code == 429:
            print(f"  github: rate limit reached after {done} star lookups")
            break
        if resp.status_code != 200:
            continue
        data = resp.json()
        done += 1
        if _paper_month(c.arxiv_id) - _month_index(iso_date(data.get("created_at"))) > 6:
            continue
        stars = int(data.get("stargazers_count") or 0)
        c.signals["gh_stars"] = stars
        if stars:
            c.mentions.append(Mention(source="github", who=data["full_name"], url=data["html_url"],
                                      text=f"{stars:,} stars", date=iso_date(data.get("created_at")),
                                      weight=stars))
    return done
