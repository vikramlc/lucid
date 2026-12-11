"""Distill without the API: prepare the exact prompt, then save a hand-written (or
chat-written) article body through the same code path the pipeline uses.

  python scripts/manual_distill.py prepare arxiv:2612.15016 out_dir/
      -> out_dir/prompt.md (system prompt + source material) and out_dir/schema.json
  python scripts/manual_distill.py save arxiv:2612.15016 body.json
      -> validates body.json against the schema and saves content/articles/<slug>.json

Useful for seeding, for testing prompt changes, or for pasting into Claude chat.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.distill import SYSTEM, _user_content, finalize  # noqa: E402
from pipeline.fulltext import get_source  # noqa: E402
from pipeline.models import load_config  # noqa: E402
from pipeline.schema import ARTICLE_SCHEMA  # noqa: E402
from pipeline.store import load_radar  # noqa: E402


def _candidate(key: str):
    _, cands = load_radar()
    for c in cands:
        if c.key == key:
            return c
    from pipeline.__main__ import _candidate_from_input
    return _candidate_from_input(key.split(":", 1)[1] if key.startswith("arxiv:") else key)


def validate(value, schema, path="$") -> list[str]:
    """Minimal checker for the subset of JSON Schema that ARTICLE_SCHEMA uses."""
    errs: list[str] = []
    t = schema.get("type")
    if t == "object":
        if not isinstance(value, dict):
            return [f"{path}: expected object"]
        for k in schema["required"]:
            if k not in value:
                errs.append(f"{path}.{k}: missing")
        for k in value:
            if k not in schema["properties"]:
                errs.append(f"{path}.{k}: unexpected key")
            else:
                errs += validate(value[k], schema["properties"][k], f"{path}.{k}")
    elif t == "array":
        if not isinstance(value, list):
            return [f"{path}: expected array"]
        for i, v in enumerate(value):
            errs += validate(v, schema["items"], f"{path}[{i}]")
    elif t == "string":
        if not isinstance(value, str):
            errs.append(f"{path}: expected string")
        elif "enum" in schema and value not in schema["enum"]:
            errs.append(f"{path}: {value!r} not in {schema['enum']}")
    elif t == "integer" and not (isinstance(value, int) and not isinstance(value, bool)):
        errs.append(f"{path}: expected integer")
    elif t == "boolean" and not isinstance(value, bool):
        errs.append(f"{path}: expected boolean")
    return errs


def main() -> int:
    cmd, key, target = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    c = _candidate(key)
    if not c:
        print(f"unknown item {key}")
        return 1
    if cmd == "prepare":
        target.mkdir(parents=True, exist_ok=True)
        src = get_source(c)
        blocks = _user_content(c, src)
        text = next(b["text"] for b in blocks if b["type"] == "text")
        (target / "prompt.md").write_text(f"# SYSTEM\n\n{SYSTEM}\n\n# USER\n\n{text}\n")
        (target / "schema.json").write_text(json.dumps(ARTICLE_SCHEMA, indent=1))
        (target / "basis.txt").write_text(src.kind)
        print(f"source: {src.kind}, {len(text):,} chars -> {target}/prompt.md")
        return 0
    if cmd in ("check", "save"):
        body = json.loads(target.read_text())
        errs = validate(body, ARTICLE_SCHEMA)
        if errs:
            print("Schema problems:\n  " + "\n  ".join(errs[:40]))
            return 1
        if cmd == "check":
            print("OK: matches the article schema")
            return 0
        basis_file = target.parent / "basis.txt"
        basis = basis_file.read_text().strip() if basis_file.exists() else "html"
        slug = finalize(c, body, basis, load_config())
        print(f"saved {slug}")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
