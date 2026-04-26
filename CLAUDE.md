# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repository is

A collection of role-specific **training-data pipelines** (one folder per business role) plus one **RAG app**. Every role project scrapes authoritative sources, distills the content into ~500-sample Unsloth-ready JSONL, and is fine-tuned into a small local Gemma model. The sibling `Accounting-RAG` project serves the Accounting corpus via FAISS retrieval + streaming chat.

Not a single codebase — a monorepo of parallel, mostly-identical Python projects generated from a shared scaffold. Changes to the scraper/builder pattern belong in `_scaffold/scaffold.py` (the generator), not in individual role folders, unless the role genuinely diverges (as `Accounting` does with its ASC corpus, and `Accounting-RAG` with its RAG layer).

## Top-level layout

- `_scaffold/` — generator + shared training launcher
  - `scaffold.py` — writes `src/scraper.py`, `src/sources.py`, `src/build_dataset.py`, `README.md`, `requirements.txt`, `.gitignore` into every role folder from a single `ROLES` config
  - `train_gemma.py` — Unsloth fine-tuning entrypoint, maps role → `data/train/<slug>_sft.jsonl`
  - `setup_train.ps1` — one-time creation of the GPU `_train/.venv`
  - `requirements-train.txt` — the heavy CUDA stack (unsloth, torch, trl, peft, bitsandbytes)
  - `run_all.ps1` / `run_short.ps1` — sequentially scrape + build across roles, reusing the Accounting venv's Python
- Role folders (uniform layout via scaffold): `Accounting/`, `CMS/`, `CustomerSupport/`, `HR/`, `Legal/`, `Marketing/`, `Sales/`, `UI-UX-Designer/`
- `Accounting/` — diverges from the template: adds `src/build_asc_dataset.py` + `src/merge_datasets.py` + `src/train_unsloth.py`, pulls from the HuggingFace GAAP & SEC Compliance corpus at `asc/all_documents.jsonl` (470k docs)
- `Accounting-RAG/` — FAISS index + FastAPI/web chat over the Accounting ASC corpus
- Empty placeholder folders (`CEO/`, `CFO/`, `COO/`, `CTO/`, `DotNetAPI-Dev/`, `NodeAPI-Dev/`, `RustAPI-Dev/`) — not yet scaffolded. To add one, append a new entry to `ROLES` in `_scaffold/scaffold.py` and run it.

## Uniform role-project shape

Every non-Accounting role has:

```
<Role>/
  .venv/                       # its own Playwright/scraping venv
  requirements.txt
  src/
    sources.py                 # List[Source] — seed URLs + allow/deny patterns
    scraper.py                 # async Playwright → data/raw/<source>/*.json
    build_dataset.py           # raw JSON → data/train/<slug>_{sft,alpaca}.jsonl
  data/
    raw/<source>/*.json        # gitignored
    train/<slug>_sft.jsonl     # ShareGPT `conversations[]` — Unsloth input
    train/<slug>_alpaca.jsonl  # {instruction, input, output}
  README.md
  scrape.log / build.log       # created by run_all.ps1
```

Slug convention: lowercase role name with `-` and spaces replaced by `_` (see `_slug()` in `scaffold.py`). E.g. `UI-UX-Designer` → `ui_ux_designer_sft.jsonl`.

### Dataset generation pattern (identical across roles)

`build_dataset.py` pulls 4 kinds of samples from each article and balances them to `TARGET_SAMPLES = 500`:
- `summary` — first N sentences as "summary" of article/chunk
- `qa` — question templates over paragraph excerpts
- `case` — triggered only if the paragraph matches the role's `CASE_KEYWORDS`
- `define` — triggered when a paragraph contains one of the role's `KEY_TERMS`

Dedup is on `output[:200]` and `(instruction[:80], output[:200])`. Samples come from *extracted* source text, not generation — assistant outputs are literally the first few sentences of matching paragraphs. There is no LLM in the build loop.

## Common commands

### Scrape + build a single role

```powershell
cd g:\AI-Agents\<Role>
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium        # first time only
python src/scraper.py              # → data/raw/<source>/*.json (incremental; existing files are skipped)
python src/build_dataset.py        # → data/train/<slug>_{sft,alpaca}.jsonl
```

### Scrape + build all roles at once

```powershell
powershell -ExecutionPolicy Bypass -File g:\AI-Agents\_scaffold\run_all.ps1
```

`run_all.ps1` reuses `Accounting\.venv\Scripts\python.exe` for every role, so that venv must exist and have the scraping deps installed. `run_short.ps1` is the same but without logfile tee.

### Regenerate all role-project files from the scaffold

```powershell
python g:\AI-Agents\_scaffold\scaffold.py
```

This **overwrites** `src/scraper.py`, `src/sources.py`, `src/build_dataset.py`, `README.md`, `requirements.txt`, `.gitignore` in every role under `ROLES`. Local edits to those files will be lost — edit the templates in `scaffold.py` instead.

### Fine-tune Gemma (shared training venv)

One-time setup:

```powershell
powershell -ExecutionPolicy Bypass -File g:\AI-Agents\_scaffold\setup_train.ps1
```

This creates `_train\.venv` with torch (CUDA 12.4), unsloth, trl, peft, bitsandbytes. Kept separate from scraper venvs because the GPU stack is heavy and version-pinned.

Train a single role (LoRA on Gemma 4 E4B 4-bit by default):

```powershell
g:\AI-Agents\_train\.venv\Scripts\python.exe g:\AI-Agents\_scaffold\train_gemma.py --role HR
```

Useful flags: `--base unsloth/gemma-4-26B-it`, `--chat-template gemma-4` (or `gemma-3` when falling back to Gemma 3 bases), `--max-steps 600`, `--save-merged` (16-bit for vLLM/TGI), `--save-gguf` (q4_k_m for Ollama / LM Studio), `--all` (every role sequentially). Outputs land in `<Role>/models/<base-slug>-<role>/` — e.g. `HR/models/gemma-4-e4b-it-hr/`. The launcher try/except falls back to the `gemma-3` chat template if the Gemma 4 one isn't in the installed Unsloth version.

### Accounting project (divergent — two corpora)

```powershell
cd g:\AI-Agents\Accounting
# (a) scraped 500-sample corpus
python src/scraper.py
python src/build_dataset.py
# (b) ~20k samples from asc/all_documents.jsonl (HF GAAP & SEC Compliance dataset)
python src/build_asc_dataset.py
# (c) merge + dedup both into data/train/accounting_{sft,alpaca}.jsonl
python src/merge_datasets.py
# (d) self-contained Unsloth fine-tune (alternative to _scaffold/train_gemma.py)
python src/train_unsloth.py
```

`merge_datasets.py` dedups on hash of `(user, output[:200])` for SFT and `(instruction, input, output[:200])` for Alpaca. `build_asc_dataset.py` is quota-balanced across XBRL tags / SEC filings / GAAP standards — tune with `--max-samples`, `--xbrl-quota`, `--sec-quota`, `--per-category-cap`.

### Accounting-RAG (FAISS + chat)

```powershell
cd g:\AI-Agents\Accounting-RAG
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env             # configure LLM_PROVIDER + token/model

# One-time index build (reads ../Accounting/asc/all_documents.jsonl)
python src/index_faiss.py --limit 10000   # smoke test first
python src/index_faiss.py                 # full 470k-doc index (hours on CPU, ~30 min on CUDA)

# Chat
python src/chat.py                                                   # terminal
uvicorn server:app --host 0.0.0.0 --port 8000 --app-dir src          # web UI at http://localhost:8000/

# Eval
python src/eval.py                                                   # default model
python src/eval.py --compare gemma4:e2b gemma4:e4b gemma4:26b gemma4:31b  # side-by-side
```

API surface (`src/server.py`): `GET /` serves `web/chat.html`, `GET /health`, `GET /models` returns the `MODEL_PROFILES` dict from `config.py`, `POST /chat` takes `{query, model, history}` and streams SSE with `{type: "sources"|"delta"|"done"}` events. History is maintained client-side (web and terminal) and sent with each turn.

## Architectural notes

- **Per-model tuning via profiles.** `Accounting-RAG/src/config.py` defines `MODEL_PROFILES` keyed by real Ollama tag (`gemma4:e2b`, `gemma4:e4b`, `gemma4:26b`, `gemma4:31b`; default `gemma4:e4b`). Each profile sets its own `top_k`, `max_context_chars`, `temperature`, `max_tokens`, and system prompt variant — smaller models get fewer/tighter passages + a terser prompt. New models should be added here rather than as conditional branches elsewhere. Setting `OLLAMA_FINETUNED_MODEL=<tag>` in `.env` prepends a fine-tuned profile to the dict (intended for the GAAP fine-tune from the sibling `Accounting` project) and makes it the default.
- **Multi-turn is client-driven.** Server is stateless; `ChatRequest.history` carries the prior user/assistant messages. `rag.MAX_HISTORY_TURNS = 6` caps the prompt. Retrieval runs on the latest query only — follow-ups inherit whatever the previous turn retrieved. The web UI (`web/chat.html`) tracks history + `sourceNumsByTurn` (per-turn citation namespacing) and resets both on Clear / model-switch. `[#N]` anchors are only generated when N is in the current turn's source set — hallucinated cite numbers stay as plain text.
- **Eval harness.** `src/eval.py` runs `eval/questions.jsonl` against any model profile and scores retrieval hit, term coverage, and refusal accuracy (for `should_answer: false` questions). `REFUSAL_MARKERS` + `is_refusal()` live in `src/guardrails.py` and are shared with the runtime path. Reports land in `eval/reports/` (gitignored). Add new questions by appending JSONL lines.
- **Guardrails** (`src/guardrails.py`) wrap every RAG call: `check_input` (empty/length), `check_retrieval` (short-circuits the LLM with a canned refusal when the top FAISS score < `RAG_MIN_SCORE`, default 0.35), `check_groundedness` (prepends/appends a `⚠` warning when a non-refusal answer has no `[#N]` citations despite retrieved passages). The retrieval-score gate is the most load-bearing — it makes "refuse out-of-corpus questions" deterministic instead of a model-behavior hope. Tune via `RAG_MIN_SCORE` / `RAG_MAX_QUERY_CHARS` in `.env`.
- **OpenAI-compatible LLM client.** `load_llm_config()` returns one `LLMConfig` regardless of provider; both GitHub Models (`models.inference.ai.azure.com`, needs `GITHUB_TOKEN` with `models:read`) and local Ollama expose an OpenAI-shaped endpoint, so the rest of the RAG code is provider-agnostic.
- **Retriever is a lazy singleton** in `server.py` — FAISS + `SentenceTransformer` load once at first request, not at import, and are shared across every model profile.
- **Scraper politeness.** Each scraper uses a descriptive `User-Agent` (`…{role}-Research-Bot`), `CONCURRENCY=4`, navigation timeout 45s, allow/deny filters in `sources.py` (blocked: `mailto:`, social, `.pdf`, `.zip`, …), per-source `max_articles` cap (default 25), and is incremental — re-runs skip existing `.json` files. Low-quality pages (`text < 600` chars, cookie-banner markers) are dropped at build time, not scrape time.
- **Windows-first.** Commands assume PowerShell and `python -m venv .venv` with `.\.venv\Scripts\Activate.ps1`. Paths like `g:\AI-Agents` are baked into `_scaffold/*.ps1` and `ROOT = Path(r"g:\AI-Agents")` in `scaffold.py` — edit these if the repo moves.
- **Two-venv split.** Scraping deps (playwright, trafilatura, bs4) live in each role's `.venv`. Training deps (torch+CUDA, unsloth, bitsandbytes) live in `_train/.venv`. The Accounting-RAG project has its own venv with a third dep set (sentence-transformers, faiss-cpu, fastapi). Don't mix.

## When editing

- **Changing scraper/builder behavior for all roles:** edit the template strings in `_scaffold/scaffold.py` and re-run it. Do NOT edit the generated `src/*.py` directly — they'll be overwritten.
- **Adding a new role:** add an entry to `ROLES` in `scaffold.py` (needs `role_context`, `system_prompt`, `audience`, `key_terms`, `case_keywords`, `sources`), run `scaffold.py`, then add the role to `ROLE_TO_FILE` in `_scaffold/train_gemma.py` so training can find the dataset.
- **Role-specific divergence:** if a role legitimately needs behavior that doesn't belong in the shared template (like Accounting's ASC corpus), let it diverge — don't contort the scaffold to cover one-off cases.
- **Index rebuilds.** `Accounting-RAG/index/` is derived data; regenerating deterministically from the corpus + `EMBED_MODEL` is expected. It's gitignored.
