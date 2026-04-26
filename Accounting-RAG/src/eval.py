"""
Eval harness for Accounting-RAG.

For each question in eval/questions.jsonl, retrieves and generates an answer,
then scores:

  retrieval_hit      — any of `expected_sources` appears as a substring of the
                       top-k hits' id / code / company / title / content.
  terms_found        — fraction of `expected_terms` (case-insensitive) present
                       in the generated answer.
  refusal_correct    — for `should_answer=false` questions, whether the answer
                       contains a refusal phrase ("not in the provided
                       sources", "cannot answer", "do not contain", etc.).

Outputs a per-question JSON line plus a summary table. A report file lands in
eval/reports/<model>-<timestamp>.json.

Run:
    python src/eval.py                     # uses DEFAULT_MODEL from .env
    python src/eval.py --model gemma4:e4b
    python src/eval.py --model gemma4:26b --limit 5
    python src/eval.py --compare gemma4:e2b gemma4:e4b gemma4:26b gemma4:31b
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional

from config import DEFAULT_MODEL_KEY, MODEL_PROFILES
from guardrails import is_refusal
from rag import Hit, Retriever, answer

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "eval" / "questions.jsonl"
REPORTS = ROOT / "eval" / "reports"


def _load_questions(path: Path, limit: Optional[int]) -> List[dict]:
    if not path.exists():
        raise SystemExit(f"Eval set not found: {path}")
    rows: List[dict] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows[:limit] if limit else rows


def _hit_haystack(h: Hit) -> str:
    md = h.metadata or {}
    bits = [
        h.id or "",
        md.get("code", "") or "",
        md.get("title", "") or "",
        md.get("company", "") or "",
        md.get("source", "") or "",
        (h.content or "")[:400],
    ]
    return " | ".join(bits).lower()


def _retrieval_hit(hits: Iterable[Hit], expected: List[str]) -> bool:
    if not expected:
        return True  # no expectation means trivially satisfied
    haystacks = [_hit_haystack(h) for h in hits]
    return any(exp.lower() in h for exp in expected for h in haystacks)


def _terms_found(text: str, expected: List[str]) -> float:
    if not expected:
        return 1.0
    low = text.lower()
    found = sum(1 for t in expected if t.lower() in low)
    return found / len(expected)


def _score_one(q: dict, text: str, hits: List[Hit]) -> dict:
    should_answer = bool(q.get("should_answer", True))
    expected_sources = q.get("expected_sources") or []
    expected_terms = q.get("expected_terms") or []

    hit = _retrieval_hit(hits, expected_sources)
    terms = _terms_found(text, expected_terms)
    refused = is_refusal(text)
    refusal_correct = refused if not should_answer else (not refused)

    return {
        "id": q.get("id"),
        "question": q.get("question"),
        "should_answer": should_answer,
        "retrieval_hit": hit,
        "terms_found": round(terms, 3),
        "refused": refused,
        "refusal_correct": refusal_correct,
        "answer_chars": len(text),
        "top_sources": [
            {
                "score": round(h.score, 3),
                "id": h.id,
                "code": (h.metadata or {}).get("code"),
                "company": (h.metadata or {}).get("company"),
                "title": (h.metadata or {}).get("title"),
            }
            for h in hits
        ],
        "answer": text,
    }


def _summarize(results: List[dict]) -> dict:
    n = len(results) or 1
    answer_rows = [r for r in results if r["should_answer"]]
    refusal_rows = [r for r in results if not r["should_answer"]]

    retrieval = sum(1 for r in answer_rows if r["retrieval_hit"]) / (len(answer_rows) or 1)
    terms = sum(r["terms_found"] for r in answer_rows) / (len(answer_rows) or 1)
    refusal = sum(1 for r in refusal_rows if r["refusal_correct"]) / (len(refusal_rows) or 1)

    return {
        "n": n,
        "n_answer": len(answer_rows),
        "n_refusal": len(refusal_rows),
        "retrieval_hit_rate": round(retrieval, 3),
        "term_coverage": round(terms, 3),
        "refusal_accuracy": round(refusal, 3) if refusal_rows else None,
    }


def _run_model(
    model_key: str,
    questions: List[dict],
    retriever: Retriever,
) -> dict:
    print(f"\n=== {model_key} ({len(questions)} questions) ===")
    t0 = time.time()
    results: List[dict] = []
    for i, q in enumerate(questions, start=1):
        print(f"  [{i:>2}/{len(questions)}] {q.get('id')}  ", end="", flush=True)
        try:
            text, hits, _ = answer(q["question"], model_key=model_key,
                                   retriever=retriever)
        except Exception as e:
            print(f"ERROR: {e}")
            results.append({
                "id": q.get("id"),
                "question": q.get("question"),
                "error": str(e),
            })
            continue
        row = _score_one(q, text, hits)
        marks = []
        marks.append("R" if row["retrieval_hit"] else "-")
        marks.append("T" if row["terms_found"] >= 0.5 else "-")
        marks.append("F" if row["refusal_correct"] else "x")
        print(f"[{''.join(marks)}]  refused={row['refused']}  terms={row['terms_found']}")
        results.append(row)

    summary = _summarize([r for r in results if "error" not in r])
    summary["elapsed_seconds"] = round(time.time() - t0, 2)
    summary["model"] = model_key

    print(f"\n  retrieval hit rate : {summary['retrieval_hit_rate']}")
    print(f"  term coverage      : {summary['term_coverage']}")
    print(f"  refusal accuracy   : {summary['refusal_accuracy']}")
    print(f"  elapsed            : {summary['elapsed_seconds']}s")

    return {"summary": summary, "results": results}


def _write_report(model_key: str, report: dict) -> Path:
    REPORTS.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe = model_key.replace(":", "_").replace("/", "_")
    path = REPORTS / f"{safe}-{ts}.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False),
                    encoding="utf-8")
    print(f"  report             : {path}")
    return path


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--model", default=None,
                   help=f"Model key from MODEL_PROFILES "
                        f"(default: {DEFAULT_MODEL_KEY}).")
    g.add_argument("--compare", nargs="+", metavar="KEY",
                   help="Run the eval against each listed model and print a "
                        "side-by-side summary.")
    ap.add_argument("--limit", type=int, default=None,
                    help="Only run the first N questions.")
    ap.add_argument("--questions", default=str(QUESTIONS),
                    help="Path to a JSONL eval set (default: eval/questions.jsonl).")
    args = ap.parse_args()

    questions = _load_questions(Path(args.questions), args.limit)
    print(f"Loaded {len(questions)} questions from {args.questions}")

    retriever = Retriever()
    keys = args.compare or [args.model or DEFAULT_MODEL_KEY]
    for k in keys:
        if k not in MODEL_PROFILES:
            raise SystemExit(
                f"Unknown model {k!r}. Available: {list(MODEL_PROFILES)}")

    reports = {}
    for k in keys:
        rep = _run_model(k, questions, retriever)
        _write_report(k, rep)
        reports[k] = rep["summary"]

    if len(keys) > 1:
        print("\n=== comparison ===")
        print(f"{'model':<24} {'retrieval':>10} {'terms':>8} {'refusal':>9} {'elapsed':>9}")
        for k in keys:
            s = reports[k]
            ref = "-" if s["refusal_accuracy"] is None else f"{s['refusal_accuracy']}"
            print(f"{k:<24} {s['retrieval_hit_rate']:>10} "
                  f"{s['term_coverage']:>8} {ref:>9} {s['elapsed_seconds']:>8}s")


if __name__ == "__main__":
    main()
