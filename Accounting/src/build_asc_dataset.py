"""
Convert the GAAP & SEC Compliance corpus (asc/all_documents.jsonl) into
Unsloth-ready SFT + Alpaca JSONL that matches the Accounting AI Agent's
existing training schema (see src/build_dataset.py).

The raw corpus is *documents*, not chat pairs:
    {"id", "content", "metadata": {"source","type","category","code","title","date","company"}}

We template each record into (instruction, input, output) triples using the
metadata, then emit:
    data/train/asc_sft.jsonl      -> {"conversations":[{role,content}...]}
    data/train/asc_alpaca.jsonl   -> {"instruction","input","output"}

Record types handled:
  - XBRL tag               (~445k) -> "Define the XBRL tag X" / "What does
                                       us-gaap:X mean?" etc.
  - SEC_FILING financial_data (~25k) -> "What did {company} report for {tag}
                                         on its {form} for {period}?"
  - GAAP_STANDARD            (5)   -> summary + 5-step breakdown prompts
                                      (high value, always kept)

The corpus is huge (470k docs) — a local LoRA finetune does not need all of
it. We cap with --max-samples (default 20,000) and balance across sources /
categories so the long tail of XBRL tags does not drown out the standards.
"""
from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional

ROOT = Path(__file__).resolve().parent.parent
ASC_JSONL = ROOT / "asc" / "all_documents.jsonl"
OUT_DIR = ROOT / "data" / "train"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SYSTEM_PROMPT = (
    "You are a meticulous U.S. GAAP and accounting-standards assistant. "
    "Cite the standard-setter (FASB, GASB, AICPA, SEC, PCAOB, IFRS, IRS) "
    "when relevant and prefer concise, professionally worded answers."
)

SEED = 42

# ---------------------------------------------------------------------------
# Content cleaners
# ---------------------------------------------------------------------------

def _clean(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _strip_heading(text: str) -> str:
    # XBRL/GAAP content starts with "# Title" — drop that for the answer body.
    return re.sub(r"^#\s+[^\n*]+", "", text).strip()


def _extract_field(text: str, field: str) -> Optional[str]:
    # Pull "**Label:** ..." / "**Documentation:** ..." style fields out of the
    # content blob. Values run until the next **Field:** marker or EOS.
    m = re.search(rf"\*\*{re.escape(field)}:\*\*\s*(.+?)(?=\s*\*\*[A-Z][A-Za-z ]+:\*\*|$)",
                  text, flags=re.S)
    return _clean(m.group(1)) if m else None


# ---------------------------------------------------------------------------
# Per-record sample generation
# ---------------------------------------------------------------------------

def _xbrl_samples(doc: Dict) -> List[Dict]:
    md = doc.get("metadata", {})
    content = doc.get("content", "")
    code = md.get("code") or md.get("title") or ""
    label = _extract_field(content, "Label") or md.get("title") or code
    documentation = _extract_field(content, "Documentation")
    version = _extract_field(content, "Version")
    category = md.get("category") or "Other"

    if not documentation or len(documentation) < 60:
        return []  # no real teaching signal

    answer_core = documentation.rstrip(".") + "."
    if version:
        answer_core += f" (Taxonomy version: {version}.)"

    tag_only = code.split(":", 1)[-1] if code else label

    prompts = [
        f"Define the XBRL tag `{code}` used in U.S. GAAP financial reporting.",
        f"What does the XBRL element **{tag_only}** represent?",
        f"Explain how the us-gaap tag `{tag_only}` is used in SEC filings, and what its label is.",
        f"A filer used the XBRL tag `{tag_only}` (label: \"{label}\") in a 10-Q. What does it mean and what category does it belong to?",
    ]
    prompt = random.choice(prompts)

    answer = (
        f"**{label}** (`{code}`) — category: *{category}*.\n\n"
        f"{answer_core}"
    )

    return [{
        "instruction": prompt,
        "input": "",
        "output": answer,
        "kind": "xbrl_tag",
        "source": "XBRL",
        "category": category,
    }]


def _sec_filing_samples(doc: Dict) -> List[Dict]:
    md = doc.get("metadata", {})
    content = doc.get("content", "")
    company = md.get("company")
    form = md.get("form") or _extract_field(content, "Form")
    period = _extract_field(content, "Period") or md.get("date")
    tag = md.get("title") or md.get("code")
    code = md.get("code") or tag
    value_str = _extract_field(content, "Value")
    accession = _extract_field(content, "Accession Number")

    if not (company and tag and value_str):
        return []

    # Format the value as a dollar amount when it looks numeric.
    try:
        val = float(value_str)
        value_fmt = f"${val:,.2f}"
    except ValueError:
        value_fmt = value_str

    pretty_period = period
    if period and re.fullmatch(r"\d{8}", str(period)):
        pretty_period = f"{period[:4]}-{period[4:6]}-{period[6:]}"

    q = (
        f"According to SEC EDGAR, what did {company} report for the XBRL "
        f"element `{code}` on its {form or 'filing'} for period "
        f"{pretty_period}?"
    )
    a_parts = [
        f"{company} reported **{value_fmt}** for `{code}` "
        f"({tag}) on its {form or 'filing'}"
    ]
    if pretty_period:
        a_parts.append(f" for the period ending {pretty_period}")
    if accession:
        a_parts.append(f" (accession number {accession})")
    answer = "".join(a_parts) + "."

    return [{
        "instruction": q,
        "input": "",
        "output": answer,
        "kind": "sec_filing",
        "source": "SEC_FILING",
        "category": md.get("category") or "Other",
    }]


STANDARD_PROMPTS = [
    "Summarize {code} ({title}) for a CPA preparing client training materials.",
    "Explain the core principle and key steps of {code}.",
    "A junior auditor asks: \"What is {code} about, and what do I need to know to apply it?\" Answer thoroughly.",
    "Walk through {code} — scope, recognition, measurement, and disclosure — at a partner-review level.",
]

def _standard_samples(doc: Dict) -> List[Dict]:
    md = doc.get("metadata", {})
    # Keep the full body — these 5 standards are gold and have no inline
    # field markers for us to strip.
    content = (doc.get("content") or "").strip()
    code = md.get("code") or ""
    title = md.get("title") or code
    if len(content) < 200:
        return []
    out = []
    for tmpl in STANDARD_PROMPTS:
        out.append({
            "instruction": tmpl.format(code=code, title=title),
            "input": "",
            "output": content,
            "kind": "standard",
            "source": "GAAP_STANDARD",
            "category": md.get("category") or "Other",
        })
    return out


# ---------------------------------------------------------------------------
# Stream + sample
# ---------------------------------------------------------------------------

def _iter_docs(path: Path) -> Iterable[Dict]:
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def build(
    max_samples: int,
    xbrl_quota: int,
    sec_quota: int,
    per_category_cap: int,
) -> List[Dict]:
    rng = random.Random(SEED)

    # Bucket XBRL tags by category so we get breadth (Assets/Liabilities/
    # Revenue/Expenses/Equity/Income/Other) rather than 20k Accounts Payable.
    xbrl_by_cat: Dict[str, List[Dict]] = defaultdict(list)
    sec_samples: List[Dict] = []
    standard_samples: List[Dict] = []

    total = 0
    for doc in _iter_docs(ASC_JSONL):
        total += 1
        src = (doc.get("metadata") or {}).get("source")
        if src == "XBRL":
            samples = _xbrl_samples(doc)
            if samples:
                cat = samples[0]["category"]
                if len(xbrl_by_cat[cat]) < per_category_cap * 4:
                    xbrl_by_cat[cat].extend(samples)
        elif src == "SEC_FILING":
            if len(sec_samples) < sec_quota * 4:
                sec_samples.extend(_sec_filing_samples(doc))
        elif src == "GAAP_STANDARD":
            standard_samples.extend(_standard_samples(doc))
        if total % 50000 == 0:
            print(f"  ...scanned {total:,} docs")
    print(f"Scanned {total:,} source documents.")

    # Balance XBRL across categories.
    xbrl_pool: List[Dict] = []
    for cat, bucket in xbrl_by_cat.items():
        rng.shuffle(bucket)
        xbrl_pool.extend(bucket[:per_category_cap])
    rng.shuffle(xbrl_pool)
    rng.shuffle(sec_samples)

    # Reserve space for the tiny (but high-value) standards bucket so it
    # always survives the final truncation to `max_samples`.
    remaining = max(0, max_samples - len(standard_samples))
    xbrl_take = min(xbrl_quota, remaining)
    sec_take = min(sec_quota, max(0, remaining - xbrl_take))

    rest: List[Dict] = []
    rest.extend(xbrl_pool[:xbrl_take])
    rest.extend(sec_samples[:sec_take])
    rng.shuffle(rest)

    picked: List[Dict] = list(standard_samples) + rest
    return picked[:max_samples]


# ---------------------------------------------------------------------------
# Writers
# ---------------------------------------------------------------------------

def write_jsonl(samples: List[Dict], prefix: str) -> None:
    sft_path = OUT_DIR / f"{prefix}_sft.jsonl"
    alp_path = OUT_DIR / f"{prefix}_alpaca.jsonl"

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
                    "kind": s.get("kind"),
                    "category": s.get("category"),
                },
            }
            alp_record = {
                "instruction": s["instruction"],
                "input": s.get("input", ""),
                "output": s["output"],
                "source": s.get("source"),
                "kind": s.get("kind"),
                "category": s.get("category"),
            }
            f_sft.write(json.dumps(sft_record, ensure_ascii=False) + "\n")
            f_alp.write(json.dumps(alp_record, ensure_ascii=False) + "\n")

    print(f"Wrote {sft_path}  ({len(samples):,} rows)")
    print(f"Wrote {alp_path}  ({len(samples):,} rows)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-samples", type=int, default=20000,
                    help="Total samples to emit (default 20,000).")
    ap.add_argument("--xbrl-quota", type=int, default=12000,
                    help="Max XBRL-tag samples (default 12,000).")
    ap.add_argument("--sec-quota", type=int, default=8000,
                    help="Max SEC-filing Q&A samples (default 8,000).")
    ap.add_argument("--per-category-cap", type=int, default=2500,
                    help="Per-category cap for XBRL samples (default 2,500).")
    ap.add_argument("--prefix", default="asc",
                    help="Output filename prefix (default 'asc').")
    args = ap.parse_args()

    random.seed(SEED)
    if not ASC_JSONL.exists():
        raise SystemExit(f"Corpus not found: {ASC_JSONL}")

    samples = build(
        max_samples=args.max_samples,
        xbrl_quota=args.xbrl_quota,
        sec_quota=args.sec_quota,
        per_category_cap=args.per_category_cap,
    )
    write_jsonl(samples, prefix=args.prefix)

    kinds = Counter(s["kind"] for s in samples)
    cats = Counter(s["category"] for s in samples)
    print("Kind distribution :", kinds.most_common())
    print("Category distribution:", cats.most_common())


if __name__ == "__main__":
    main()
