"""
Terminal chat loop for the ASC RAG with per-model profiles.

Commands:
    /model <key>   switch model (e.g. /model gemma3:12b)
    /models        list available models
    /reset         clear conversation history
    /quit          exit
"""
from __future__ import annotations

import sys

from config import DEFAULT_MODEL_KEY, MODEL_PROFILES, get_profile
from rag import Retriever, stream


def _print_models(current: str) -> None:
    print("\nAvailable models:")
    for key, p in MODEL_PROFILES.items():
        mark = "*" if key == current else " "
        print(f" {mark} {key:<14}  k={p.top_k:<2}  temp={p.temperature}  {p.description}")
    print()


def _print_sources(hits) -> None:
    print("\n\nSources:")
    for n, h in enumerate(hits, start=1):
        md = h.metadata or {}
        bits = [md.get("source"), md.get("code") or md.get("title")]
        if md.get("company"):
            bits.append(md["company"])
        if md.get("date"):
            bits.append(md["date"])
        tag = " · ".join(b for b in bits if b)
        print(f"  [#{n}] score={h.score:.3f}  {tag}")


def main() -> None:
    current = DEFAULT_MODEL_KEY
    get_profile(current)  # validate default exists
    print("Accounting-RAG — local, fully offline")
    _print_models(current)
    print(f"Current model: {current}")
    print("Ask a GAAP/SEC question, or /model <key>, /models, /reset, /quit.\n")

    retriever = Retriever()
    history: list[dict] = []

    while True:
        try:
            q = input("you ▸ ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not q:
            continue
        if q.lower() in ("/quit", "/exit", "/q"):
            return
        if q.lower() == "/models":
            _print_models(current)
            continue
        if q.lower() == "/reset":
            history.clear()
            print("→ conversation reset\n")
            continue
        if q.lower().startswith("/model "):
            new_key = q.split(None, 1)[1].strip()
            if new_key not in MODEL_PROFILES:
                print(f"Unknown model {new_key!r}. Known: {list(MODEL_PROFILES)}")
                continue
            current = new_key
            history.clear()
            print(f"→ switched to {current} (conversation reset)\n")
            continue

        hits = []
        answer_text = ""
        print(f"bot ({current}) ▸ ", end="", flush=True)
        try:
            for delta, new_hits, _profile in stream(q, model_key=current,
                                                    retriever=retriever,
                                                    history=history):
                if new_hits:
                    hits = new_hits
                if delta:
                    sys.stdout.write(delta)
                    sys.stdout.flush()
                    answer_text += delta
        except Exception as e:
            print(f"\n[error] {e}")
            continue

        if answer_text:
            history.append({"role": "user", "content": q})
            history.append({"role": "assistant", "content": answer_text})

        _print_sources(hits)
        print()


if __name__ == "__main__":
    main()
