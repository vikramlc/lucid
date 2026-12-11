"""Used by .github/workflows/request.yml: distill the links found in a GitHub issue.

Reads the issue text from the ISSUE_TEXT environment variable (never from the shell
command line), so nothing in an issue can be executed.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.__main__ import _candidate_from_input  # noqa: E402
from pipeline.distill import access_problem, distill_one  # noqa: E402
from pipeline.models import load_config  # noqa: E402
from site_builder.build import build  # noqa: E402

PATTERN = re.compile(
    r"(?:arxiv\.org/(?:abs|pdf|html)/\d{4}\.\d{4,5}|huggingface\.co/papers/\d{4}\.\d{4,5}"
    r"|youtu\.be/[\w-]{11}|youtube\.com/(?:watch\?v=|shorts/|live/)[\w-]{11}|\b\d{4}\.\d{4,5}\b)")


def main() -> int:
    text = os.environ.get("ISSUE_TEXT", "")
    items = list(dict.fromkeys(PATTERN.findall(text)))[:3]
    if not items:
        print("No arXiv, Hugging Face or YouTube link found in the issue.")
        return 1
    cfg = load_config()
    problem = access_problem(cfg)
    if problem:
        print(f"Can't write articles: {problem}.")
        return 1
    base = cfg["site"].get("base_url", "").rstrip("/")
    links = []
    for item in items:
        c = _candidate_from_input(item)
        slug = distill_one(c, cfg) if c else None
        if slug:
            links.append(f"{base}/a/{slug}.html")
    build(cfg)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as fh:
            fh.write(f"slugs={' '.join(links)}\n")
    return 0 if links else 1


if __name__ == "__main__":
    sys.exit(main())
