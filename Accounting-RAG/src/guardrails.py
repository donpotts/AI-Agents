"""
Lightweight guardrails for the RAG flow. Three checks, in order:

  1. check_input(query)          — input sanity (empty / too long)
  2. check_retrieval(hits, ...)  — refuse out-of-corpus queries based on top
                                   FAISS score (avoids LLM hallucinations
                                   when the question isn't in the corpus)
  3. check_groundedness(ans, hits) — warn when the answer lacks `[#N]`
                                     citations despite passages being
                                     retrieved

The retrieval threshold is the single most impactful knob — bge-small cosine
scores for on-topic passages are typically 0.55–0.85, while unrelated queries
("weather in Paris") score under ~0.25. MIN_RETRIEVAL_SCORE defaults to 0.35
to give a safety margin; override with RAG_MIN_SCORE in .env.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import List, Literal, Optional

# ---------------------------------------------------------------------------
# Tunables
# ---------------------------------------------------------------------------

MAX_QUERY_CHARS = int(os.getenv("RAG_MAX_QUERY_CHARS", "2000"))
MIN_RETRIEVAL_SCORE = float(os.getenv("RAG_MIN_SCORE", "0.35"))
GROUNDEDNESS_WARNING = (
    "⚠ This answer does not cite any retrieved source. Treat it as "
    "unverified — re-ask with more specific GAAP/SEC terms or switch to a "
    "larger model.\n\n"
)

# Phrases that indicate the model declined to answer. Used to (a) suppress
# the groundedness warning on refusals and (b) score `refusal_correct` in
# eval.py. Keep lowercase.
REFUSAL_MARKERS: tuple[str, ...] = (
    "not in the provided sources",
    "not in the provided context",
    "do not contain",
    "does not contain",
    "cannot answer",
    "can't answer",
    "unable to answer",
    "no information",
    "not found in the context",
    "not available in the",
    "out of scope",
)


def is_refusal(text: str) -> bool:
    low = (text or "").lower()
    return any(m in low for m in REFUSAL_MARKERS)


# ---------------------------------------------------------------------------
# Check result
# ---------------------------------------------------------------------------

Action = Literal["allow", "refuse", "warn"]


@dataclass
class GuardrailResult:
    passed: bool
    action: Action
    reason: Optional[str] = None       # internal/debug string
    message: Optional[str] = None      # user-facing text (refuse/warn)


_ALLOW = GuardrailResult(True, "allow")


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def check_input(query: str) -> GuardrailResult:
    if query is None or not query.strip():
        return GuardrailResult(
            False, "refuse",
            reason="empty query",
            message="Please ask a question.",
        )
    if len(query) > MAX_QUERY_CHARS:
        return GuardrailResult(
            False, "refuse",
            reason=f"query {len(query)} chars > {MAX_QUERY_CHARS}",
            message=(f"Your question is too long ({len(query)} chars). "
                     f"Please keep it under {MAX_QUERY_CHARS} characters."),
        )
    return _ALLOW


def check_retrieval(hits, threshold: float = MIN_RETRIEVAL_SCORE) -> GuardrailResult:
    """hits: List[Hit]-like — anything with a `.score` float attribute."""
    if not hits:
        return GuardrailResult(
            False, "refuse",
            reason="no hits",
            message=("I cannot answer that — the question does not appear in "
                     "the provided sources (GAAP standards, XBRL tags, and "
                     "SEC filings in this corpus)."),
        )
    top = max(h.score for h in hits)
    if top < threshold:
        return GuardrailResult(
            False, "refuse",
            reason=f"top score {top:.3f} < {threshold}",
            message=("I cannot answer that — the question does not appear in "
                     "the provided sources. The closest match was a weak "
                     f"fit (similarity {top:.2f} < threshold {threshold:.2f}). "
                     "Try rephrasing with specific ASC codes, XBRL tags, or "
                     "SEC filing terms."),
        )
    return _ALLOW


_CITATION_RE = re.compile(r"\[#\d+\]")


def check_groundedness(answer: str, hits) -> GuardrailResult:
    """Warn if a non-refusal answer contains zero `[#N]` citations despite
    passages having been retrieved. Does not block the answer — just flags."""
    if not answer or is_refusal(answer):
        return _ALLOW
    if not hits:
        return _ALLOW
    if _CITATION_RE.search(answer):
        return _ALLOW
    return GuardrailResult(
        False, "warn",
        reason="no citations in answer",
        message=GROUNDEDNESS_WARNING,
    )


# ---------------------------------------------------------------------------
# Summary for logging/telemetry
# ---------------------------------------------------------------------------

def summary() -> dict:
    return {
        "max_query_chars": MAX_QUERY_CHARS,
        "min_retrieval_score": MIN_RETRIEVAL_SCORE,
    }
