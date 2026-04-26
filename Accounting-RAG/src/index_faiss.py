"""
Build a FAISS index over asc/all_documents.jsonl.

Outputs:
    index/asc.faiss        — IndexFlatIP (cosine on normalized vectors)
    index/asc_meta.jsonl   — one line per vector, same order as the index:
                             {"row": N, "id": ..., "content": ..., "metadata": {...}}

Run:
    python src/index_faiss.py                  # all 470k docs
    python src/index_faiss.py --limit 10000    # quick smoke test
    python src/index_faiss.py --batch 128      # embed-batch size
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable, List

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from tqdm import tqdm

from config import CORPUS_JSONL, EMBED_MODEL, FAISS_PATH, INDEX_DIR, META_PATH


def _iter_docs(path: Path, limit: int | None) -> Iterable[dict]:
    with path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            if limit is not None and i >= limit:
                return
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def _embed_text_for(doc: dict) -> str:
    # Concatenate a short title/code prefix with the content so the embedding
    # reflects both the identifier and the body. bge-small benefits from a
    # query-style prefix during *retrieval*, but not when indexing passages.
    md = doc.get("metadata") or {}
    head_bits = [md.get("code"), md.get("title"), md.get("category")]
    head = " | ".join(b for b in head_bits if b)
    body = doc.get("content", "") or ""
    return (head + "\n" + body).strip() if head else body


def build(limit: int | None, batch: int, device: str | None) -> None:
    if not CORPUS_JSONL.exists():
        raise SystemExit(f"Corpus not found: {CORPUS_JSONL}")
    INDEX_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Embedding model : {EMBED_MODEL}")
    print(f"Corpus          : {CORPUS_JSONL}")
    print(f"Output index    : {FAISS_PATH}")
    print(f"Output metadata : {META_PATH}")

    model = SentenceTransformer(EMBED_MODEL, device=device)
    dim = model.get_sentence_embedding_dimension()
    print(f"Embedding dim   : {dim}")

    index = faiss.IndexFlatIP(dim)  # cosine on L2-normalized vectors

    # Stream: build batches on the fly so we don't hold 470k strings in RAM.
    meta_file = META_PATH.open("w", encoding="utf-8")
    n_written = 0

    batch_texts: List[str] = []
    batch_meta: List[dict] = []

    def flush():
        nonlocal n_written
        if not batch_texts:
            return
        vecs = model.encode(
            batch_texts,
            batch_size=min(batch, len(batch_texts)),
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        ).astype(np.float32)
        index.add(vecs)
        for meta in batch_meta:
            meta_file.write(json.dumps(meta, ensure_ascii=False) + "\n")
        n_written += len(batch_texts)
        batch_texts.clear()
        batch_meta.clear()

    try:
        for i, doc in enumerate(tqdm(_iter_docs(CORPUS_JSONL, limit),
                                     desc="Embedding", unit="doc")):
            batch_texts.append(_embed_text_for(doc))
            batch_meta.append({
                "row": i,
                "id": doc.get("id"),
                "content": doc.get("content", ""),
                "metadata": doc.get("metadata") or {},
            })
            if len(batch_texts) >= batch:
                flush()
        flush()
    finally:
        meta_file.close()

    print(f"\nIndexed vectors : {index.ntotal:,}")
    faiss.write_index(index, str(FAISS_PATH))
    print(f"Wrote {FAISS_PATH}")
    print(f"Wrote {META_PATH} ({n_written:,} rows)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None,
                    help="Only index the first N documents (smoke test).")
    ap.add_argument("--batch", type=int, default=128,
                    help="Embedding batch size.")
    ap.add_argument("--device", default=None,
                    help="'cpu', 'cuda', 'cuda:0' ... default = auto.")
    args = ap.parse_args()
    build(limit=args.limit, batch=args.batch, device=args.device)


if __name__ == "__main__":
    main()
