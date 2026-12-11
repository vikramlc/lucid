"""Each source module exposes fetch(cfg: dict, since: datetime) -> list[Candidate].

To add a new source (Reddit, a newsletter, a conference site...), drop a module in
this package with that function and list it in SOURCES below.
"""
from . import arxiv, bluesky, hackernews, huggingface, x, youtube

SOURCES = {
    "huggingface": huggingface,
    "arxiv": arxiv,
    "hackernews": hackernews,
    "x": x,
    "bluesky": bluesky,
    "youtube": youtube,
}
