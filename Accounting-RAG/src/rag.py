"""
Retrieval-augmented generation over the ASC FAISS index.

Exports:
    Retriever  — FAISS + metadata lookup (shared across models)
    answer()   — non-streaming answer (string), takes optional model key
    stream()   — generator yielding token chunks
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional

import faiss
import numpy as np
from openai import OpenAI

from config import (
    EMBED_MODEL,
    FAISS_PATH,
    META_PATH,
    ModelProfile,
    get_profile,
    load_llm_config,
)
from guardrails import (
    check_groundedness,
    check_input,
    check_retrieval,
)


# bge-small recommends this prefix on the *query* side only.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

# Over-fetch multiplier: ask FAISS for k * OVERFETCH hits so we still have
# enough substantive sources after low-value ones are filtered out.
OVERFETCH = 6
MAX_FETCH = 60


# Markers that indicate an XBRL-tag passage carries no real documentation —
# just camelCase boilerplate. Bge-small embeds them as on-topic when the tag
# name overlaps the query, so we have to filter them after retrieval.
_NO_DOC_MARKERS = (
    "no documentation available",
    "documentation: none",
    "documentation: n/a",
)
_DOC_RE = re.compile(r"\*\*Documentation:\*\*\s*([^\n*]+)", re.IGNORECASE)


def _is_low_value(content: str) -> bool:
    """True if the passage carries no substance beyond XBRL boilerplate.

    A passage is "low value" when its `**Documentation:**` field is empty or
    one of the known no-doc markers, AND it contains no other narrative text
    (i.e., the body is just `# XBRL Tag:`, `**Label:**`, `**Version:**`,
    `**Source:**`, `**Tag:**` lines)."""
    if not content or len(content) < 60:
        return True
    low = content.lower()

    m = _DOC_RE.search(content)
    has_no_doc = False
    if m:
        doc = m.group(1).strip().lower()
        if not doc or any(mk in doc for mk in _NO_DOC_MARKERS):
            has_no_doc = True
    elif any(mk in low for mk in _NO_DOC_MARKERS):
        has_no_doc = True

    if not has_no_doc:
        return False

    # Documentation is missing — check whether anything else in the body
    # is substantive. Strip the boilerplate-prefixed lines and count chars.
    lines = content.splitlines()
    boilerplate_prefixes = (
        "# xbrl tag:", "**label:**", "**version:**", "**documentation:**",
        "**source:**", "**tag:**", "**period:**", "**form:**",
        "**fiscal year:**", "**company:**", "**xbrl tag:**",
        "# financial data point",
    )
    substantive_chars = 0
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        sl = s.lower()
        if any(sl.startswith(p) for p in boilerplate_prefixes):
            continue
        substantive_chars += len(s)
    return substantive_chars < 80


@dataclass
class Hit:
    row: int
    score: float
    id: str
    content: str
    metadata: dict


class Retriever:
    def __init__(self) -> None:
        if not FAISS_PATH.exists() or not META_PATH.exists():
            raise SystemExit(
                f"Index missing. Run:  python src/index_faiss.py\n"
                f"  expected: {FAISS_PATH}\n  and: {META_PATH}"
            )
        self.index = faiss.read_index(str(FAISS_PATH))
        self.meta: List[dict] = []
        with Path(META_PATH).open("r", encoding="utf-8") as f:
            for line in f:
                self.meta.append(json.loads(line))
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(EMBED_MODEL)

    def search(self, query: str, k: int) -> List[Hit]:
        # Over-fetch so we can drop low-value passages and still return k.
        fetch_k = min(max(k * OVERFETCH, 20), MAX_FETCH)
        vec = self.model.encode(
            [QUERY_PREFIX + query],
            convert_to_numpy=True,
            normalize_embeddings=True,
        ).astype(np.float32)
        scores, idxs = self.index.search(vec, fetch_k)
        out: List[Hit] = []
        for s, i in zip(scores[0].tolist(), idxs[0].tolist()):
            if i < 0:
                continue
            m = self.meta[i]
            content = m.get("content", "")
            if _is_low_value(content):
                continue
            out.append(Hit(
                row=m["row"],
                score=float(s),
                id=m.get("id", ""),
                content=content,
                metadata=m.get("metadata") or {},
            ))
            if len(out) >= k:
                break
        return out


def _format_context(hits: List[Hit], max_chars: int) -> str:
    lines = []
    for n, h in enumerate(hits, start=1):
        md = h.metadata
        tag_bits = [md.get("source"), md.get("code") or md.get("title")]
        if md.get("company"):
            tag_bits.append(md["company"])
        if md.get("date"):
            tag_bits.append(md["date"])
        tag = " · ".join(b for b in tag_bits if b)
        body = (h.content or "").strip()
        if len(body) > max_chars:
            body = body[:max_chars].rstrip() + "…"
        lines.append(f"[#{n}] {tag}\n{body}")
    return "\n\n".join(lines)


MAX_HISTORY_TURNS = 6  # cap prior turns to keep prompt from ballooning


def _clean_history(history: Optional[List[dict]]) -> List[dict]:
    """Keep only user/assistant turns, in order, capped to the last
    2*MAX_HISTORY_TURNS messages. Drops anything else (system, tool, etc.) and
    tolerates missing fields."""
    if not history:
        return []
    out: List[dict] = []
    for m in history:
        role = (m or {}).get("role")
        content = (m or {}).get("content")
        if role in ("user", "assistant") and isinstance(content, str) and content:
            out.append({"role": role, "content": content})
    return out[-2 * MAX_HISTORY_TURNS:]


def _build_messages(
    query: str,
    hits: List[Hit],
    profile: ModelProfile,
    history: Optional[List[dict]] = None,
) -> list[dict]:
    context = _format_context(hits, profile.max_context_chars) or "(no retrieved passages)"
    user = f"Retrieved context:\n\n{context}\n\n---\nQuestion: {query}"
    return [
        {"role": "system", "content": profile.system_prompt},
        *_clean_history(history),
        {"role": "user", "content": user},
    ]


def _client(profile: ModelProfile):
    cfg = load_llm_config(model_override=profile.ollama_tag)
    return OpenAI(base_url=cfg.base_url, api_key=cfg.api_key), cfg


def answer(
    query: str,
    model_key: Optional[str] = None,
    retriever: Optional[Retriever] = None,
    history: Optional[List[dict]] = None,
) -> tuple[str, List[Hit], ModelProfile]:
    profile = get_profile(model_key)

    gate_in = check_input(query)
    if not gate_in.passed:
        return gate_in.message or "", [], profile

    retriever = retriever or Retriever()
    hits = retriever.search(query, k=profile.top_k)

    gate_ret = check_retrieval(hits)
    if not gate_ret.passed:
        return gate_ret.message or "", hits, profile

    client, cfg = _client(profile)
    resp = client.chat.completions.create(
        model=cfg.model,
        messages=_build_messages(query, hits, profile, history=history),
        temperature=profile.temperature,
        max_tokens=profile.max_tokens,
    )
    text = resp.choices[0].message.content or ""

    gate_gr = check_groundedness(text, hits)
    if not gate_gr.passed and gate_gr.message:
        text = gate_gr.message + text
    return text, hits, profile


def stream(
    query: str,
    model_key: Optional[str] = None,
    retriever: Optional[Retriever] = None,
    history: Optional[List[dict]] = None,
) -> Iterable[tuple[str, List[Hit], ModelProfile]]:
    """Yields (delta_text, hits, profile). First yield has text='' and the
    hits+profile; subsequent yields have text deltas and empty hits.

    Guardrails may short-circuit the LLM call: an input or retrieval refusal
    is emitted as a single delta, followed by no further deltas. A
    groundedness warning is appended as a final delta after the LLM's stream
    completes."""
    profile = get_profile(model_key)

    gate_in = check_input(query)
    if not gate_in.passed:
        yield "", [], profile
        if gate_in.message:
            yield gate_in.message, [], profile
        return

    retriever = retriever or Retriever()
    hits = retriever.search(query, k=profile.top_k)
    yield "", hits, profile

    gate_ret = check_retrieval(hits)
    if not gate_ret.passed:
        if gate_ret.message:
            yield gate_ret.message, [], profile
        return

    client, cfg = _client(profile)
    stream_resp = client.chat.completions.create(
        model=cfg.model,
        messages=_build_messages(query, hits, profile, history=history),
        temperature=profile.temperature,
        max_tokens=profile.max_tokens,
        stream=True,
    )
    accumulated = []
    for chunk in stream_resp:
        delta = chunk.choices[0].delta.content if chunk.choices else None
        if delta:
            accumulated.append(delta)
            yield delta, [], profile

    gate_gr = check_groundedness("".join(accumulated), hits)
    if not gate_gr.passed and gate_gr.message:
        yield "\n\n" + gate_gr.message, [], profile
