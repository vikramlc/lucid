"""Generate the static website from content/ into dist/.

Pure static output: host it anywhere (GitHub Pages, Cloudflare Pages, Netlify, S3).
All links are relative, so it also works from a sub-folder or straight off the disk.
"""
from __future__ import annotations

import json
import re
import shutil
from collections import Counter, defaultdict
from datetime import date, datetime
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markdown_it import MarkdownIt
from markupsafe import Markup
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name
from pygments.util import ClassNotFound

from pipeline.models import ROOT
from pipeline.schema import VERDICTS
from pipeline.store import load_articles, load_radar, load_state
from .evidence import load_evidence

HERE = Path(__file__).resolve().parent
DIST = ROOT / "dist"

_md = MarkdownIt("commonmark", {"html": False})
_fmt = HtmlFormatter(nowrap=True)


# --- template filters --------------------------------------------------------------------

def md(text: str) -> Markup:
    return Markup(_md.render(text or ""))


def mdi(text: str) -> Markup:
    return Markup(_md.renderInline(text or ""))


def code(src: str, lang: str = "python") -> Markup:
    try:
        lexer = get_lexer_by_name((lang or "text").lower())
    except ClassNotFound:
        lexer = TextLexer()
    return Markup(highlight(src or "", lexer, _fmt))


def nice_date(iso: str) -> str:
    try:
        d = date.fromisoformat(iso[:10])
    except (TypeError, ValueError):
        return iso or ""
    return f"{d.day} {d.strftime('%b %Y')}"


def compact(n) -> str:
    n = float(n or 0)
    for unit, size in (("M", 1e6), ("K", 1e3)):
        if n >= size:
            return f"{n / size:.1f}".rstrip("0").rstrip(".") + unit
    return str(int(n))


# --- derived fields ----------------------------------------------------------------------

def _words(a: dict) -> int:
    parts = [a.get(k, "") for k in ("tldr", "eli12", "the_problem", "why_it_matters")]
    parts += [f"{i['title']} {i['explanation']} {i['analogy']}" for i in a.get("key_ideas", [])]
    parts += [a.get("worked_example", {}).get("body", "")]
    parts += [f"{s['step']} {s['detail']}" for s in a.get("how_it_works", [])]
    parts += [f"{r['finding']} {r['what_it_means']}" for r in a.get("results", [])]
    b = a.get("build", {})
    parts += [b.get("summary", "")] + [s.get("explanation", "") for s in b.get("steps", [])]
    parts += a.get("limitations", [])
    return len(" ".join(parts).split())


def buzz(a: dict) -> list[str]:
    s = a.get("signals", {})
    out = []
    if s.get("hf_upvotes"):
        out.append(f"{compact(s['hf_upvotes'])} upvotes on Hugging Face")
    if s.get("hn_points"):
        out.append(f"{compact(s['hn_points'])} points on Hacker News")
    if s.get("x_mentions"):
        out.append(f"{s['x_mentions']} researcher post{'s' if s['x_mentions'] > 1 else ''} on X")
    if s.get("bsky_mentions"):
        out.append(f"{s['bsky_mentions']} post{'s' if s['bsky_mentions'] > 1 else ''} on Bluesky")
    if s.get("reddit_points"):
        out.append(f"{compact(s['reddit_points'])} upvotes on Reddit")
    elif s.get("reddit_mentions"):
        out.append(f"{s['reddit_mentions']} Reddit thread{'s' if s['reddit_mentions'] > 1 else ''}")
    if s.get("gh_stars"):
        out.append(f"{compact(s['gh_stars'])} stars on GitHub")
    if s.get("yt_views"):
        out.append(f"{compact(s['yt_views'])} views")
    return out


def enrich(a: dict) -> dict:
    a["minutes"] = max(3, round(_words(a) / 220) + len(a.get("build", {}).get("steps", [])))
    a["brief_minutes"] = max(1, round(len(a.get("tldr", "").split()) / 220))
    a["basis_label"] = {"html": "Full paper text", "pdf": "Full paper PDF", "transcript": "Video transcript", "abstract": "Abstract only"}.get(a.get("basis"), "Source basis unknown")
    a["verdict_label"] = VERDICTS.get(a.get("verdict", {}).get("level", ""), "")
    a["buzz"] = buzz(a)
    a["has_build"] = a.get("build", {}).get("kind") in ("from_scratch", "use_it") and bool(a["build"].get("steps"))
    src = a.get("source", {})
    links = []
    if src.get("video_id"):
        links.append(("Watch the video", src["url"]))
    else:
        links.append(("arXiv", src.get("url")))
        if src.get("pdf_url"):
            links.append(("PDF", src["pdf_url"]))
        key = src.get("key", "")
        if key.startswith("arxiv:"):
            links.append(("Hugging Face", f"https://huggingface.co/papers/{key[6:]}"))
    if src.get("code_url"):
        links.append(("Code", src["code_url"]))
    a["links"] = [(label, url) for label, url in links if url]
    return a


def card(a: dict) -> dict:
    """The small record the home page uses for filtering, sorting and search."""
    src = a["source"]
    return {
        "slug": a["slug"], "headline": a["headline"], "one": a["one_liner"], "tldr": a["tldr"],
        "date": a["date"], "pub": src.get("published", ""), "kind": a["kind"], "tags": a["tags"],
        "level": a["difficulty"], "verdict": a["verdict"]["level"], "vlabel": a["verdict_label"],
        "min": a["minutes"], "build": a["has_build"], "score": a.get("score", 0),
        "buzz": a["buzz"][:1], "title": src.get("title", ""),
        "by": (src.get("channel") or ", ".join(src.get("authors", [])[:3])),
    }


def related(a: dict, all_articles: list[dict], n: int = 3) -> list[dict]:
    tags = set(a["tags"])
    scored = [(len(tags & set(b["tags"])), b["date"], b) for b in all_articles if b["slug"] != a["slug"]]
    scored = [x for x in scored if x[0] > 0]
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [b for _, _, b in scored[:n]]


def weeks(articles: list[dict]) -> list[dict]:
    groups: dict[tuple, list] = defaultdict(list)
    for a in articles:
        y, w, _ = date.fromisoformat(a["date"]).isocalendar()
        groups[(y, w)].append(a)
    out = []
    for (y, w), items in sorted(groups.items(), reverse=True):
        monday = date.fromisocalendar(y, w, 1)
        sunday = date.fromisocalendar(y, w, 7)
        items.sort(key=lambda a: a.get("score", 0), reverse=True)
        tags = Counter(t for a in items for t in a["tags"]).most_common(4)
        out.append({"id": f"{y}-w{w:02d}", "label": f"{monday.day} {monday.strftime('%b')} – {sunday.day} {sunday.strftime('%b %Y')}",
                    "articles": items, "tags": tags})
    return out


def _json_for_html(data) -> Markup:
    return Markup(json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))


# --- build -------------------------------------------------------------------------------

def build(cfg: dict) -> Path:
    site = cfg["site"]
    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(["html", "xml"]),
                      trim_blocks=True, lstrip_blocks=True)
    env.filters.update(md=md, mdi=mdi, code=code, nice_date=nice_date, compact=compact, urlq=quote)
    env.globals.update(site=site, category=cfg.get("category", {}), now=datetime.now().astimezone(),
                       build_id=datetime.now().strftime("%Y%m%d%H%M"))

    articles = [enrich(a) for a in load_articles()]
    articles.sort(key=lambda a: (a["date"], a.get("score", 0)), reverse=True)
    evidence = load_evidence(ROOT / "content" / "evidence.json", articles)
    for a in articles:
        a["evidence"] = evidence.get(a["slug"], [])
    state = load_state()
    crawled_at, radar = load_radar()

    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "a").mkdir(parents=True)
    shutil.copytree(HERE / "static", DIST / "static")
    (DIST / "static" / "code.css").write_text(HtmlFormatter(style="github-dark").get_style_defs(".code"))

    def render(name: str, out: str, **ctx) -> None:
        root = "../" * out.count("/")
        (DIST / out).write_text(env.get_template(name).render(root=root, page=out, **ctx))

    tag_counts = Counter(t for a in articles for t in a["tags"]).most_common()
    render("index.html", "index.html", articles=articles, cards=_json_for_html([card(a) for a in articles]),
           tag_counts=tag_counts, crawled_at=crawled_at)
    for i, a in enumerate(articles):
        render("article.html", f"a/{a['slug']}.html", a=a, related=related(a, articles),
               newer=articles[i - 1] if i > 0 else None,
               older=articles[i + 1] if i + 1 < len(articles) else None)
    render("weekly.html", "weekly.html", weeks=weeks(articles))

    radar_rows = []
    top_score = max((c.score for c in radar), default=1) or 1
    for c in radar[:80]:
        radar_rows.append({"c": c, "slug": state["done"].get(c.key), "skipped": c.key in state["skipped"],
                           "pct": round(100 * c.score / top_score), "buzz": buzz({"signals": c.signals})})
    render("radar.html", "radar.html", rows=radar_rows, crawled_at=crawled_at, total=len(radar))
    render("about.html", "about.html", count=len(articles))
    render("evidence.html", "evidence.html", articles=articles,
           mapped=[a for a in articles if a["evidence"]])
    render("labs.html", "labs.html")

    # RSS + sitemap for readers and search engines
    base = site.get("base_url", "").rstrip("/")
    render("feed.xml", "feed.xml", items=articles[:50], base=base,
           rfc822=lambda iso: format_datetime(datetime.fromisoformat(iso[:10] + "T08:00:00+00:00")))
    urls = [f"{base}/", f"{base}/weekly.html", f"{base}/radar.html", f"{base}/about.html", f"{base}/evidence.html", f"{base}/labs.html"]
    urls += [f"{base}/a/{a['slug']}.html" for a in articles]
    (DIST / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    (DIST / ".nojekyll").write_text("")
    print(f"Built {len(articles)} articles -> {DIST}")
    return DIST


if __name__ == "__main__":
    from pipeline.models import load_config
    build(load_config())
