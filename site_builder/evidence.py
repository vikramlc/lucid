"""Editorial source mappings, kept separate from model-generated articles.

The model never grants itself a review or reproduction badge. A mapping means
only that a paraphrase has a versioned source location; it is not peer review.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlsplit


def load_evidence(path: Path, articles: list[dict]) -> dict[str, list[dict]]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    if data.get("version") != 1 or not isinstance(data.get("articles"), dict):
        raise ValueError("Evidence file must have version 1 and an articles mapping")
    known = {a["slug"]: a for a in articles}
    result = {}
    for slug, claims in data["articles"].items():
        if slug not in known:
            raise ValueError(f"Evidence refers to an unknown article: {slug}")
        if not isinstance(claims, list):
            raise ValueError(f"Evidence claims must be a list: {slug}")
        ids = set()
        for claim in claims:
            for key in ("id", "claim", "support", "limitation", "source_url", "source_label", "checked_at"):
                if not isinstance(claim.get(key), str) or not claim[key].strip():
                    raise ValueError(f"Evidence is missing {key}: {slug}")
            if not re.fullmatch(r"[a-z0-9-]+", claim["id"]) or claim["id"] in ids:
                raise ValueError(f"Invalid or duplicate evidence id: {slug}")
            ids.add(claim["id"])
            url = urlsplit(claim["source_url"])
            paper_id = known[slug].get("source", {}).get("key", "").removeprefix("arxiv:")
            # Start with arXiv passage mappings. Add other source types explicitly.
            if (url.scheme != "https" or url.netloc != "arxiv.org"
                    or not re.fullmatch(r"/html/" + re.escape(paper_id) + r"v\d+", url.path)
                    or not url.fragment):
                raise ValueError(f"Evidence must link a versioned passage of its own paper: {slug}")
        result[slug] = claims
    return result
