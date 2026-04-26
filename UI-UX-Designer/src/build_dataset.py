"""Build a 500-sample fine-tuning dataset for Gemma (Unsloth) from scraped
UI-UX-Designer content. Outputs JSONL in both ShareGPT and Alpaca formats."""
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

SYSTEM_PROMPT = 'You are a senior product / UI-UX design assistant grounded in usability research, accessibility (WCAG 2.2), and modern design-system practice. Cite the publisher (NN/g, Smashing, A List Apart, Material) when relevant.'
ROLE_CONTEXT = 'product design, UI/UX, and accessibility (WCAG)'
AUDIENCE = 'a product designer / design-system lead audience'

KEY_TERMS = ['WCAG', 'accessibility', 'a11y', 'contrast ratio', 'ARIA', 'design system', 'component library', 'design tokens', 'Figma', 'prototype', 'wireframe', 'user flow', 'journey map', 'persona', 'heuristic', 'usability test', 'cognitive load', 'affordance', 'IA', 'information architecture', 'responsive', 'mobile-first', 'dark mode', 'interaction design', 'motion', 'empty state', 'error state']
CASE_KEYWORDS = ['case study', 'redesign', 'usability', 'research findings', 'experiment', 'results', 'uplift']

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
    if junk_hits >= 4 and len(text) < 4000:
        return True
    head = low[:800]
    if "cookie" in head and ("consent" in head or "preferences" in head):
        return True
    return False


def _iter_articles() -> Iterable[Dict]:
    for path in RAW_DIR.rglob("*.json"):
        try:
            art = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if _is_low_quality(art.get("text", "")):
            continue
        yield art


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


SUMMARY_PROMPTS = [
    f"Summarize the following {ROLE_CONTEXT} article in 3-5 sentences for {AUDIENCE}.",
    f"Provide a concise executive summary of this {ROLE_CONTEXT} update.",
    "In plain English, what does this article say? Keep it under 120 words.",
    f"Give a leadership briefing on the key points of this {ROLE_CONTEXT} piece.",
]

QA_PROMPTS = [
    "Based on the passage, answer: {q}",
    "Using only the text below, respond to: {q}",
    "Per the source material, {q}",
]

CASE_PROMPTS = [
    f"Analyze the following {ROLE_CONTEXT} case study. Identify (1) the situation, "
    "(2) the approach or framework applied, and (3) the outcome or guidance.",
    f"Walk through this {ROLE_CONTEXT} scenario as if briefing a leadership team.",
    "Extract the facts, the core question, and the conclusion from this excerpt.",
]

DEFINE_PROMPTS = [
    f"Define '{{term}}' as it appears in this {ROLE_CONTEXT} context.",
    f"Explain what '{{term}}' means in {ROLE_CONTEXT}, using the passage as your basis.",
]

QUESTION_TEMPLATES = [
    "what change or insight does this article introduce?",
    "who is affected by what is described?",
    "what is the recommended action or next step?",
    "what is the rationale provided?",
    "what metrics or outcomes are mentioned?",
    "what risks or trade-offs are raised?",
    "what tools or frameworks are referenced?",
]


def _chunks(paras: List[str], size: int = 3) -> List[str]:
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
    out = []
    if len(text) >= 800:
        out.append({"instruction": random.choice(SUMMARY_PROMPTS),
                    "input": text[:2400],
                    "output": _first_sentences(text, n=random.randint(3, 5)),
                    "kind": "summary"})
    for chunk in _chunks(paras, size=3):
        out.append({"instruction": random.choice(SUMMARY_PROMPTS),
                    "input": chunk,
                    "output": _first_sentences(chunk, n=random.randint(2, 4)),
                    "kind": "summary"})
    return out


def _qa_samples(article: Dict) -> List[Dict]:
    paras = _split_paragraphs(_clean(article["text"]))
    out = []
    for para in paras:
        for q in QUESTION_TEMPLATES:
            out.append({"instruction": random.choice(QA_PROMPTS).format(q=q),
                        "input": para,
                        "output": _first_sentences(para, n=random.randint(2, 4)),
                        "kind": "qa"})
    return out


def _case_samples(article: Dict) -> List[Dict]:
    text = _clean(article["text"])
    if not any(k in text.lower() for k in CASE_KEYWORDS):
        return []
    title = (article.get("title") or "the matter").strip()
    paras = _split_paragraphs(text)
    out = [{"instruction": random.choice(CASE_PROMPTS),
            "input": text[:2400],
            "output": (f"Situation: {title}.\n"
                       f"Facts: {_first_sentences(text, n=2)}\n"
                       f"Approach / Outcome: {_first_sentences(text, n=6)}"),
            "kind": "case"}]
    for para in paras:
        out.append({"instruction": random.choice(CASE_PROMPTS),
                    "input": para,
                    "output": (f"Situation: {title}.\n"
                               f"Facts: {_first_sentences(para, n=2)}\n"
                               f"Approach / Outcome: {_first_sentences(para, n=4)}"),
                    "kind": "case"})
    return out


def _define_samples(article: Dict) -> List[Dict]:
    text = _clean(article["text"])
    out = []
    for para in _split_paragraphs(text):
        present = [t for t in KEY_TERMS
                   if re.search(rf"\b{re.escape(t)}\b", para, re.I)]
        for term in present:
            out.append({"instruction": random.choice(DEFINE_PROMPTS).format(term=term),
                        "input": para,
                        "output": _first_sentences(para, n=3),
                        "kind": "define"})
    return out


GENERATORS = [_summary_samples, _qa_samples, _case_samples, _define_samples]


def build() -> List[Dict]:
    articles = list(_iter_articles())
    if not articles:
        raise SystemExit("No raw articles. Run `python src/scraper.py` first.")
    print(f"Loaded {len(articles)} articles from {RAW_DIR}")

    pool: List[Dict] = []
    for art in articles:
        for gen in GENERATORS:
            for s in gen(art):
                s["source_url"] = art.get("url")
                s["source"] = art.get("source")
                pool.append(s)
    print(f"Candidate pool size: {len(pool)}")

    rng = random.Random(SEED)
    rng.shuffle(pool)

    seen_out, seen_pair = set(), set()
    samples: List[Dict] = []
    by_kind: Dict[str, List[Dict]] = {}
    for s in pool:
        by_kind.setdefault(s["kind"], []).append(s)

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
            if out_key in seen_out or pair_key in seen_pair: continue
            if len(s["output"]) < 80: continue
            seen_out.add(out_key); seen_pair.add(pair_key)
            samples.append(s)
            if len(samples) >= TARGET_SAMPLES: break

    if len(samples) < TARGET_SAMPLES:
        for s in pool:
            pair_key = (s["instruction"][:80], s["output"][:200])
            if pair_key in seen_pair: continue
            if len(s["output"]) < 80: continue
            seen_pair.add(pair_key)
            samples.append(s)
            if len(samples) >= TARGET_SAMPLES: break

    print(f"Built {len(samples)} samples")
    return samples[:TARGET_SAMPLES]


def write_jsonl(samples: List[Dict]):
    sft = OUT_DIR / "ui_ux_designer_sft.jsonl"
    alp = OUT_DIR / "ui_ux_designer_alpaca.jsonl"
    with sft.open("w", encoding="utf-8") as fs, alp.open("w", encoding="utf-8") as fa:
        for s in samples:
            user_msg = s["instruction"]
            if s.get("input"):
                user_msg = f"{s['instruction']}\n\n---\n{s['input']}"
            fs.write(json.dumps({
                "conversations": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                    {"role": "assistant", "content": s["output"]},
                ],
                "metadata": {"source": s.get("source"),
                             "source_url": s.get("source_url"),
                             "kind": s.get("kind")},
            }, ensure_ascii=False) + "\n")
            fa.write(json.dumps({
                "instruction": s["instruction"],
                "input": s.get("input", ""),
                "output": s["output"],
                "source": s.get("source"),
                "source_url": s.get("source_url"),
                "kind": s.get("kind"),
            }, ensure_ascii=False) + "\n")
    print(f"Wrote {sft}")
    print(f"Wrote {alp}")


if __name__ == "__main__":
    samples = build()
    write_jsonl(samples)
    from collections import Counter
    print("Kind distribution:", Counter(s["kind"] for s in samples))
    print("Source distribution:", Counter(s["source"] for s in samples))
