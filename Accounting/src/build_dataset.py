"""
Build a 500-sample fine-tuning dataset for Gemma (Unsloth) from scraped GAAP
content.

Output formats (both written):
- data/train/gaap_sft.jsonl      -> {"conversations":[{"role":"user","content":...},
                                                       {"role":"assistant","content":...}]}
- data/train/gaap_alpaca.jsonl   -> {"instruction":..., "input":..., "output":...}

The generator is purely extractive / template-based so every "answer" is
grounded in the source text (no hallucinated law). Each sample carries
`source_url` metadata for traceability.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Iterable, List, Dict

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "train"
OUT_DIR.mkdir(parents=True, exist_ok=True)

TARGET_SAMPLES = 500
SEED = 42
random.seed(SEED)

SYSTEM_PROMPT = (
    "You are a meticulous U.S. GAAP and accounting-standards assistant. "
    "Cite the standard-setter (FASB, GASB, AICPA, SEC, PCAOB, IFRS, IRS) "
    "when relevant and prefer concise, professionally worded answers."
)

# ---------------------------------------------------------------------------
# Article loading & cleaning
# ---------------------------------------------------------------------------

def _iter_articles() -> Iterable[Dict]:
    for path in RAW_DIR.rglob("*.json"):
        try:
            art = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if _is_low_quality(art.get("text", "")):
            continue
        yield art


JUNK_MARKERS = (
    "cookies", "cookie", "privacy policy", "manage consent",
    "strictly necessary", "targeting cookies", "performance cookies",
    "functional cookies", "javascript is required", "enable javascript",
    "subscribe to our newsletter", "skip to main content",
)


def _is_low_quality(text: str) -> bool:
    if not text or len(text) < 600:
        return True
    low = text.lower()
    junk_hits = sum(low.count(m) for m in JUNK_MARKERS)
    # If junk markers dominate, drop it.
    if junk_hits >= 4 and len(text) < 4000:
        return True
    # Drop if the first 800 chars look like a cookie/consent banner.
    head = low[:800]
    if "cookie" in head and ("consent" in head or "preferences" in head):
        return True
    return False


def _clean(text: str) -> str:
    text = re.sub(r"\s+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def _split_paragraphs(text: str) -> List[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    out = []
    for p in paras:
        if not (200 <= len(p) <= 1800):
            continue
        low = p.lower()
        if sum(low.count(m) for m in JUNK_MARKERS) >= 2:
            continue
        out.append(p)
    return out


def _first_sentences(text: str, n: int = 3) -> str:
    sents = re.split(r"(?<=[.!?])\s+", text)
    return " ".join(sents[:n]).strip()


# ---------------------------------------------------------------------------
# Sample templates
# ---------------------------------------------------------------------------

SUMMARY_PROMPTS = [
    "Summarize the following accounting update in 3-5 sentences for a CPA audience.",
    "Provide a concise executive summary of this GAAP-related article.",
    "In plain English, what does this guidance say? Keep it under 120 words.",
    "Give a partner-level briefing on the key points of this release.",
]

QA_PROMPTS = [
    "Based on the passage, answer: {q}",
    "Using only the text below, respond to: {q}",
    "Per the source material, {q}",
]

CASE_PROMPTS = [
    "Analyze the following accounting case study. Identify (1) the issue, "
    "(2) the relevant standard or rule, and (3) the resolution or guidance.",
    "Walk through this enforcement / case scenario as if briefing an audit team.",
    "Extract the facts, the GAAP/regulatory question, and the conclusion from this excerpt.",
]

DEFINE_PROMPTS = [
    "Define '{term}' as it appears in this accounting context.",
    "Explain what '{term}' means in the context of U.S. GAAP, using the passage as your basis.",
]

KEY_TERMS = [
    "ASC", "ASU", "GAAP", "IFRS", "PCAOB", "SEC", "FASB", "GASB",
    "internal control", "revenue recognition", "lease", "impairment",
    "fair value", "going concern", "materiality", "consolidation",
    "deferred tax", "goodwill", "segment reporting", "disclosure",
    "audit opinion", "internal audit", "fraud", "non-GAAP",
    "stock-based compensation", "credit losses", "CECL", "hedge accounting",
]

QUESTION_TEMPLATES = [
    "what change does this guidance introduce?",
    "who is affected by the rule discussed?",
    "what is the effective date or timeline mentioned?",
    "what is the rationale provided by the standard-setter?",
    "what disclosures are required as a result?",
    "what risks or compliance concerns are raised?",
    "what enforcement action or penalty is discussed, if any?",
]


def _chunks(paras: List[str], size: int = 3) -> List[str]:
    """Group consecutive paragraphs into windows so summaries differ."""
    out = []
    for i in range(0, len(paras), size):
        chunk = "\n\n".join(paras[i:i + size]).strip()
        if len(chunk) >= 400:
            out.append(chunk)
    return out


def _summary_samples(article: Dict) -> List[Dict]:
    text = _clean(article["text"])
    paras = _split_paragraphs(text)
    if len(text) < 600:
        return []
    samples = []
    # Whole-article summary
    if len(text) >= 800:
        samples.append({
            "instruction": random.choice(SUMMARY_PROMPTS),
            "input": text[:2400],
            "output": _first_sentences(text, n=random.randint(3, 5)),
            "kind": "summary",
        })
    # Section summaries from chunks
    for chunk in _chunks(paras, size=3):
        samples.append({
            "instruction": random.choice(SUMMARY_PROMPTS),
            "input": chunk,
            "output": _first_sentences(chunk, n=random.randint(2, 4)),
            "kind": "summary",
        })
    return samples


def _qa_samples(article: Dict) -> List[Dict]:
    paras = _split_paragraphs(_clean(article["text"]))
    samples = []
    for para in paras:
        for q in QUESTION_TEMPLATES:
            samples.append({
                "instruction": random.choice(QA_PROMPTS).format(q=q),
                "input": para,
                "output": _first_sentences(para, n=random.randint(2, 4)),
                "kind": "qa",
            })
    return samples


def _case_samples(article: Dict) -> List[Dict]:
    text = _clean(article["text"])
    if not any(k in text.lower() for k in
               ("case", "enforcement", "settle", "violat", "v.", "litigation",
                "complaint", "no-action", "release no", "alleg", "charge")):
        return []
    title = (article.get("title") or "the matter").strip()
    paras = _split_paragraphs(text)
    samples = []
    # Full-article case brief
    samples.append({
        "instruction": random.choice(CASE_PROMPTS),
        "input": text[:2400],
        "output": (
            f"Issue: {title}.\n"
            f"Facts: {_first_sentences(text, n=2)}\n"
            f"Guidance / Resolution: {_first_sentences(text, n=6)}"
        ),
        "kind": "case",
    })
    # Per-paragraph mini-briefs
    for para in paras:
        samples.append({
            "instruction": random.choice(CASE_PROMPTS),
            "input": para,
            "output": (
                f"Issue: {title}.\n"
                f"Facts: {_first_sentences(para, n=2)}\n"
                f"Guidance / Resolution: {_first_sentences(para, n=4)}"
            ),
            "kind": "case",
        })
    return samples


def _define_samples(article: Dict) -> List[Dict]:
    text = _clean(article["text"])
    samples = []
    for para in _split_paragraphs(text):
        present = [t for t in KEY_TERMS
                   if re.search(rf"\b{re.escape(t)}\b", para, re.I)]
        for term in present:
            samples.append({
                "instruction": random.choice(DEFINE_PROMPTS).format(term=term),
                "input": para,
                "output": _first_sentences(para, n=3),
                "kind": "define",
            })
    return samples


GENERATORS = [_summary_samples, _qa_samples, _case_samples, _define_samples]


# ---------------------------------------------------------------------------
# Build dataset
# ---------------------------------------------------------------------------

def build() -> List[Dict]:
    articles = list(_iter_articles())
    if not articles:
        raise SystemExit(
            "No raw articles found. Run `python src/scraper.py` first."
        )
    print(f"Loaded {len(articles)} articles from {RAW_DIR}")

    # Expand every article through every generator into a candidate pool.
    pool: List[Dict] = []
    for art in articles:
        for gen in GENERATORS:
            for sample in gen(art):
                sample["source_url"] = art.get("url")
                sample["source"] = art.get("source")
                pool.append(sample)

    print(f"Candidate pool size: {len(pool)}")

    # Deduplicate on (instruction, output[:200]) and on output[:200] alone
    # to avoid near-duplicate answers.
    rng = random.Random(SEED)
    rng.shuffle(pool)

    seen_out: set[str] = set()
    seen_pair: set[tuple[str, str]] = set()
    samples: List[Dict] = []

    # Round 1: strict dedup, balanced across kinds
    by_kind: Dict[str, List[Dict]] = {}
    for s in pool:
        by_kind.setdefault(s["kind"], []).append(s)

    # Interleave kinds to keep distribution balanced
    iters = {k: iter(v) for k, v in by_kind.items()}
    while len(samples) < TARGET_SAMPLES and iters:
        for k in list(iters.keys()):
            try:
                s = next(iters[k])
            except StopIteration:
                del iters[k]
                continue
            out_key = s["output"][:200]
            pair_key = (s["instruction"][:80], out_key)
            if out_key in seen_out or pair_key in seen_pair:
                continue
            if len(s["output"]) < 80:
                continue
            seen_out.add(out_key)
            seen_pair.add(pair_key)
            samples.append(s)
            if len(samples) >= TARGET_SAMPLES:
                break

    # Round 2: if still short, relax to pair-only dedup
    if len(samples) < TARGET_SAMPLES:
        for s in pool:
            pair_key = (s["instruction"][:80], s["output"][:200])
            if pair_key in seen_pair:
                continue
            if len(s["output"]) < 80:
                continue
            seen_pair.add(pair_key)
            samples.append(s)
            if len(samples) >= TARGET_SAMPLES:
                break

    print(f"Built {len(samples)} samples")
    return samples[:TARGET_SAMPLES]


def write_jsonl(samples: List[Dict]):
    sft_path = OUT_DIR / "gaap_sft.jsonl"
    alp_path = OUT_DIR / "gaap_alpaca.jsonl"

    with sft_path.open("w", encoding="utf-8") as f_sft, \
         alp_path.open("w", encoding="utf-8") as f_alp:
        for s in samples:
            user_msg = s["instruction"]
            if s.get("input"):
                user_msg = f"{s['instruction']}\n\n---\n{s['input']}"
            sft_record = {
                "conversations": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                    {"role": "assistant", "content": s["output"]},
                ],
                "metadata": {
                    "source": s.get("source"),
                    "source_url": s.get("source_url"),
                    "kind": s.get("kind"),
                },
            }
            alp_record = {
                "instruction": s["instruction"],
                "input": s.get("input", ""),
                "output": s["output"],
                "source": s.get("source"),
                "source_url": s.get("source_url"),
                "kind": s.get("kind"),
            }
            f_sft.write(json.dumps(sft_record, ensure_ascii=False) + "\n")
            f_alp.write(json.dumps(alp_record, ensure_ascii=False) + "\n")

    print(f"Wrote {sft_path}")
    print(f"Wrote {alp_path}")


if __name__ == "__main__":
    samples = build()
    write_jsonl(samples)
    # tiny stats
    from collections import Counter
    print("Kind distribution:", Counter(s["kind"] for s in samples))
    print("Source distribution:", Counter(s["source"] for s in samples))
