"""Get the full source material for a candidate: paper text, PDF, or video transcript."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

from bs4 import BeautifulSoup

from .models import Candidate, http_get

# About 60k tokens. Main text comes first in arXiv HTML; anything cut is appendix.
MAX_CHARS = int(os.environ.get("LUCID_MAX_SOURCE_CHARS", 250_000))


@dataclass
class Source:
    kind: str              # "html" | "pdf" | "transcript" | "abstract"
    text: str = ""
    pdf: bytes = b""
    truncated: bool = False


def _arxiv_html_text(arxiv_id: str) -> str | None:
    resp = http_get(f"https://arxiv.org/html/{arxiv_id}", timeout=60)
    if resp.status_code != 200 or "ltx_document" not in resp.text:
        return None
    soup = BeautifulSoup(resp.text, "html.parser")
    doc = soup.find("article") or soup.find(class_="ltx_document") or soup.body
    for sel in ["script", "style", "nav", "header", "footer", ".ltx_bibliography",
                ".ltx_page_footer", ".ltx_TOC", ".package-alerts", "button"]:
        for el in doc.select(sel):
            el.decompose()
    for m in doc.find_all("math"):          # keep equations as their LaTeX source
        m.replace_with(f" ${m.get('alttext', '').strip()}$ ")
    for h in doc.find_all(re.compile("^h[1-6]$")):
        h.insert_before("\n\n## ")
    for el in doc.find_all(["p", "figcaption", "li", "tr", "div"]):
        el.append("\n")
    text = doc.get_text(" ")
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def _arxiv_pdf(arxiv_id: str) -> bytes | None:
    resp = http_get(f"https://arxiv.org/pdf/{arxiv_id}", timeout=90)
    if resp.status_code == 200 and resp.content[:4] == b"%PDF" and len(resp.content) < 30_000_000:
        return resp.content
    return None


def _transcript(video_id: str) -> str | None:
    from youtube_transcript_api import YouTubeTranscriptApi
    from youtube_transcript_api.proxies import GenericProxyConfig

    proxy = os.environ.get("YT_PROXY_URL")
    api = YouTubeTranscriptApi(proxy_config=GenericProxyConfig(http_url=proxy, https_url=proxy) if proxy else None)
    try:
        snippets = list(api.fetch(video_id, languages=("en", "en-US", "en-GB")))
    except Exception as exc:
        print(f"  transcript unavailable for {video_id}: {exc.__class__.__name__}")
        return None
    # One timestamp per ~30 seconds keeps it readable and lets articles cite moments.
    lines, last = [], -999.0
    for s in snippets:
        if s.start - last >= 30:
            m, sec = divmod(int(s.start), 60)
            h, m = divmod(m, 60)
            stamp = f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"
            lines.append(f"\n[{stamp}] ")
            last = s.start
        lines.append(s.text.replace("\n", " ") + " ")
    return "".join(lines).strip()


def get_source(c: Candidate) -> Source:
    if c.video_id:
        text = _transcript(c.video_id)
        if not text:
            return Source("abstract", text=c.summary)
        return Source("transcript", text=text[:MAX_CHARS], truncated=len(text) > MAX_CHARS)
    if c.arxiv_id:
        text = _arxiv_html_text(c.arxiv_id)
        if text and len(text) > 3000:
            return Source("html", text=text[:MAX_CHARS], truncated=len(text) > MAX_CHARS)
        pdf = _arxiv_pdf(c.arxiv_id)
        if pdf:
            return Source("pdf", pdf=pdf)
    return Source("abstract", text=c.summary)
