"""Each source module exposes fetch(cfg: dict, since: datetime) -> list[Candidate].

To add a new source (a newsletter, a conference site...), drop a module in
this package with that function and list it in SOURCES below.
"""
from . import arxiv, bluesky, github, hackernews, huggingface, reddit, x, youtube

SOURCES = {
    "huggingface": huggingface,
    "arxiv": arxiv,
    "hackernews": hackernews,
    "reddit": reddit,
    "github": github,
    "x": x,
    "bluesky": bluesky,
    "youtube": youtube,
}
