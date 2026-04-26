"""
Merge the scraped-GAAP and ASC-corpus training sets into the final
Accounting-AI-Agent training files.

Inputs (any that exist are merged):
    data/train/gaap_sft.jsonl     + gaap_alpaca.jsonl    (from build_dataset.py)
    data/train/asc_sft.jsonl      + asc_alpaca.jsonl     (from build_asc_dataset.py)

Outputs:
    data/train/accounting_sft.jsonl      <- point Unsloth at this
    data/train/accounting_alpaca.jsonl

We deduplicate on a hash of (instruction, first 200 chars of output) so the
same question/answer does not appear twice.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable, Set

ROOT = Path(__file__).resolve().parent.parent
TRAIN = ROOT / "data" / "train"

SFT_INPUTS = [TRAIN / "gaap_sft.jsonl", TRAIN / "asc_sft.jsonl"]
ALP_INPUTS = [TRAIN / "gaap_alpaca.jsonl", TRAIN / "asc_alpaca.jsonl"]

SFT_OUT = TRAIN / "accounting_sft.jsonl"
ALP_OUT = TRAIN / "accounting_alpaca.jsonl"


def _key_sft(rec: dict) -> str:
    convo = rec.get("conversations", [])
    user = next((m["content"] for m in convo if m["role"] == "user"), "")
    asst = next((m["content"] for m in convo if m["role"] == "assistant"), "")
    return hashlib.md5((user.strip() + "||" + asst.strip()[:200]).encode("utf-8")).hexdigest()


def _key_alp(rec: dict) -> str:
    return hashlib.md5(
        ((rec.get("instruction", "") + "||" + rec.get("input", ""))
         + "||" + rec.get("output", "")[:200]).encode("utf-8")
    ).hexdigest()


def _stream(paths: Iterable[Path]) -> Iterable[dict]:
    for p in paths:
        if not p.exists():
            continue
        with p.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def merge(inputs, out_path: Path, key_fn):
    seen: Set[str] = set()
    n_in = n_out = 0
    with out_path.open("w", encoding="utf-8") as fout:
        for rec in _stream(inputs):
            n_in += 1
            k = key_fn(rec)
            if k in seen:
                continue
            seen.add(k)
            fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n_out += 1
    print(f"{out_path.name}: {n_out:,} unique of {n_in:,} input rows")


if __name__ == "__main__":
    merge(SFT_INPUTS, SFT_OUT, _key_sft)
    merge(ALP_INPUTS, ALP_OUT, _key_alp)
    print(f"\nPoint Unsloth at: {SFT_OUT}  (or {ALP_OUT})")
