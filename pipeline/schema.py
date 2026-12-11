"""The shape of a distilled article. Claude's output is constrained to this JSON schema."""

TAGS = [
    "LLMs", "Agents", "Reasoning", "Coding", "Vision", "Multimodal", "Video", "Audio & speech",
    "Image generation", "Robotics", "World models", "Reinforcement learning", "Training",
    "Fine-tuning", "Efficiency", "Retrieval & memory", "Data", "Evaluation", "Safety & alignment",
    "Interpretability", "Theory", "Science", "Systems & hardware", "Industry & policy",
]

VERDICTS = {
    "major": "Big deal",
    "notable": "Worth knowing",
    "incremental": "Solid step",
    "niche": "Niche",
    "early": "Too early to tell",
}

BUILD_KINDS = ["from_scratch", "use_it", "none"]


def _obj(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props,
            "required": required if required is not None else list(props), "additionalProperties": False}


def _arr(items: dict) -> dict:
    return {"type": "array", "items": items}


S = {"type": "string"}

ARTICLE_SCHEMA = _obj({
    "is_relevant": {"type": "boolean"},
    "relevance_note": S,
    "headline": S,
    "one_liner": S,
    "tldr": S,
    "eli12": S,
    "the_problem": S,
    "why_it_matters": S,
    "key_ideas": _arr(_obj({"title": S, "explanation": S, "analogy": S})),
    "worked_example": _obj({"title": S, "body": S}),
    "how_it_works": _arr(_obj({"step": S, "detail": S})),
    "results": _arr(_obj({"finding": S, "what_it_means": S})),
    "build": _obj({
        "kind": {"type": "string", "enum": BUILD_KINDS},
        "summary": S,
        "time_estimate": S,
        "prerequisites": _arr(S),
        "compute": S,
        "steps": _arr(_obj({"title": S, "explanation": S, "language": S, "code": S})),
        "pitfalls": _arr(S),
        "how_to_check": S,
    }),
    "limitations": _arr(S),
    "glossary": _arr(_obj({"term": S, "definition": S})),
    "quiz": _arr(_obj({"question": S, "options": _arr(S), "answer_index": {"type": "integer"},
                       "explanation": S})),
    "verdict": _obj({"level": {"type": "string", "enum": list(VERDICTS)}, "take": S}),
    "tags": _arr({"type": "string", "enum": TAGS}),
    "difficulty": {"type": "string", "enum": ["beginner", "intermediate", "advanced"]},
    "who_should_read": _arr(S),
    "learn_first": _arr(_obj({"concept": S, "why": S})),
    "key_moments": _arr(_obj({"time": S, "label": S})),
})
