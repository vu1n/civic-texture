"""Transparent keyword/regex theme classifiers (weak labels).

Each theme compiles its terms into one alternation regex with a left word-boundary so
inflections match ("fines", "fined") but embeddings do not ("define", "refine"). Returns,
per chunk: which themes fired, matched terms, a confidence, and an evidence excerpt.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .schemas import THEMES


def _compile(term: str) -> re.Pattern:
    # Spaces/hyphens in a phrase become flexible whitespace; left boundary, open right end.
    body = re.escape(term.lower())
    body = body.replace(r"\ ", r"[\s\-]+").replace(r"\-", r"[\s\-]+")
    return re.compile(r"(?<![a-z])" + body, re.IGNORECASE)


# theme_key -> list[(canonical_term, compiled_pattern)]
_THEME_PATTERNS: dict[str, list[tuple[str, re.Pattern]]] = {
    t["key"]: [(term, _compile(term)) for term in t["terms"]] for t in THEMES
}


@dataclass
class ThemeHit:
    theme: str
    confidence: float
    matched_terms: list[str]
    excerpt: str


def _excerpt(text: str, at: int, width: int = 240) -> str:
    start = max(0, at - width // 3)
    end = min(len(text), at + (2 * width) // 3)
    # Snap to word edges.
    if start > 0:
        sp = text.find(" ", start)
        start = sp + 1 if 0 <= sp < at else start
    if end < len(text):
        sp = text.rfind(" ", at, end)
        end = sp if sp > at else end
    snippet = text[start:end].strip().replace("\n", " ")
    snippet = re.sub(r"\s+", " ", snippet)
    return ("… " if start > 0 else "") + snippet + (" …" if end < len(text) else "")


def _confidence(n_terms: int) -> float:
    # 1 term -> 0.45, 2 -> 0.63, 3 -> 0.81, 4+ -> capped near 1.0.
    return round(min(1.0, 0.45 + 0.18 * (n_terms - 1)), 2)


def classify(header: str | None, content: str | None) -> list[ThemeHit]:
    """Return the themes that fired for one law chunk (empty if none)."""
    text = f"{header or ''}\n{content or ''}"
    low = text.lower()
    hits: list[ThemeHit] = []
    for theme, patterns in _THEME_PATTERNS.items():
        matched: list[str] = []
        first_at: int | None = None
        for term, pat in patterns:
            m = pat.search(low)
            if m:
                matched.append(term)
                if first_at is None or m.start() < first_at:
                    first_at = m.start()
        if matched:
            hits.append(
                ThemeHit(
                    theme=theme,
                    confidence=_confidence(len(matched)),
                    matched_terms=matched,
                    excerpt=_excerpt(text, first_at or 0),
                )
            )
    return hits


def classify_to_dict(header: str | None, content: str | None) -> dict:
    """Classification shaped for downstream aggregation + law cards."""
    hits = classify(header, content)
    flags = {f"theme_{h.theme}": True for h in hits}
    if hits:
        top = max(hits, key=lambda h: h.confidence)
        union_terms: list[str] = []
        for h in hits:
            for t in h.matched_terms:
                if t not in union_terms:
                    union_terms.append(t)
    else:
        top = None
        union_terms = []
    return {
        "themes": [h.theme for h in hits],
        "flags": flags,
        "per_theme": {h.theme: {"confidence": h.confidence, "matched_terms": h.matched_terms} for h in hits},
        "top_theme": top.theme if top else None,
        "confidence": top.confidence if top else 0.0,
        "matched_terms": union_terms,
        "excerpt": top.excerpt if top else _excerpt(f"{header or ''} {content or ''}", 0),
    }
