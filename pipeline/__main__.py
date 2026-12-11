"""Command line for Lucid.

  python -m pipeline crawl            find and rank new papers/videos  -> content/radar.json
  python -m pipeline distill [-n N]   write articles for the top N new items on the radar
  python -m pipeline add URL [URL…]   write an article for a specific paper or video right now
  python -m pipeline build            generate the static site          -> dist/
  python -m pipeline run              crawl + distill + build (what the daily job runs)
  python -m pipeline serve            build, then preview at http://localhost:8000
"""
from __future__ import annotations

import argparse
import os
import re
import sys

from .models import Candidate, find_arxiv_ids, http_get, load_config, now_utc


def _candidate_from_input(text: str) -> Candidate | None:
    from .sources.arxiv import lookup

    ids = find_arxiv_ids(text) or ([text] if re.fullmatch(r"\d{4}\.\d{4,5}", text) else [])
    if ids:
        meta = lookup(ids[:1]).get(ids[0])
        if meta:
            meta.first_seen = now_utc().date().isoformat()
            return meta
        return None
    m = re.search(r"(?:youtu\.be/|v=|/shorts/|/live/)([\w-]{11})", text)
    if m:
        vid = m.group(1)
        url = f"https://www.youtube.com/watch?v={vid}"
        info = http_get("https://www.youtube.com/oembed", params={"url": url, "format": "json"})
        data = info.json() if info.status_code == 200 else {}
        today = now_utc().date().isoformat()
        return Candidate(key=f"youtube:{vid}", kind="video", title=data.get("title", vid), url=url,
                         authors=[data.get("author_name", "")], channel=data.get("author_name", ""),
                         published=today, first_seen=today)
    return None


def _warn(msg: str) -> None:
    """Print a warning; inside GitHub Actions also show it on the run's summary page."""
    print(f"Warning: {msg}")
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"::warning title=Articles not written::{msg}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("crawl")
    p_d = sub.add_parser("distill")
    p_d.add_argument("-n", type=int, default=None, help="max papers this run")
    p_a = sub.add_parser("add")
    p_a.add_argument("inputs", nargs="+", help="arXiv id/URL, Hugging Face paper URL, or YouTube URL")
    sub.add_parser("build")
    p_r = sub.add_parser("run")
    p_r.add_argument("-n", type=int, default=None)
    p_s = sub.add_parser("serve")
    p_s.add_argument("--port", type=int, default=8000)
    args = ap.parse_args(argv)
    cfg = load_config()

    if args.cmd in ("crawl", "run"):
        from .crawl import run as crawl_run
        cands = crawl_run(cfg)
    problem = None
    if args.cmd in ("distill", "run", "add"):
        from .distill import access_problem
        problem = access_problem(cfg)
        if problem:
            _warn(f"skipping article writing: {problem}.")
            if args.cmd != "run":
                return 1
    if args.cmd in ("distill", "run") and not problem:
        from .crawl import pick
        from .distill import distill_one
        from .store import load_radar
        if args.n is not None:
            cfg["distill"]["max_papers_per_run"] = args.n
        if args.cmd == "distill":
            _, cands = load_radar()
        todo = pick(cands, cfg)
        print(f"Distilling {len(todo)} item(s)…")
        for c in todo:
            distill_one(c, cfg)
    if args.cmd == "add":
        from .distill import distill_one
        failures = 0
        for text in args.inputs:
            c = _candidate_from_input(text.strip())
            if not c:
                print(f"Couldn't recognise {text!r} as an arXiv paper or YouTube video.")
                failures += 1
                continue
            if not distill_one(c, cfg):
                failures += 1
        if failures:
            return 1
    if args.cmd in ("build", "run", "serve", "add"):
        from site_builder.build import build
        build(cfg)
    if args.cmd == "serve":
        import functools
        import http.server
        from .models import ROOT
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT / "dist"))
        print(f"Serving on http://localhost:{args.port} (Ctrl+C to stop)")
        http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler).serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
