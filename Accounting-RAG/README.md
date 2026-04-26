# Accounting-RAG

Chat with the **GAAP & SEC Compliance Dataset** (`../Accounting/asc/all_documents.jsonl` — 470,151 documents covering XBRL tags, SEC EDGAR filings, and FASB ASC standards) using retrieval-augmented generation.

Architecture:

```
  asc/all_documents.jsonl
          │
          ▼
  src/index_faiss.py        ── bge-small-en-v1.5 ──▶  index/asc.faiss
                                                      index/asc_meta.jsonl
          │
          ▼
  src/rag.py  ── retrieves top-k, calls LLM (GitHub Models or Ollama)
          │
          ├── src/chat.py        terminal chat
          └── src/server.py      FastAPI + web/chat.html
```

## Setup

```powershell
cd g:\AI-Agents\Accounting-RAG
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edit .env — set GITHUB_TOKEN (or switch LLM_PROVIDER=ollama)
```

## 1. Build the FAISS index

One-time job. On CPU, indexing all 470k docs takes several hours; on a CUDA GPU, ~15–45 min.

```powershell
# Smoke test with 10k docs first (few minutes on CPU)
python src/index_faiss.py --limit 10000

# Full index — 470,151 documents
python src/index_faiss.py

# Force GPU (if PyTorch sees CUDA)
python src/index_faiss.py --device cuda
```

Outputs:
- `index/asc.faiss` — FAISS `IndexFlatIP` (cosine similarity on normalized embeddings)
- `index/asc_meta.jsonl` — one line per vector with id, content, metadata

## 2. Chat

### Terminal

```powershell
python src/chat.py
```

### Web UI + API

```powershell
uvicorn server:app --host 0.0.0.0 --port 8000 --app-dir src
```

Then open http://localhost:8000/. The UI streams the answer and shows the retrieved sources beneath it.

The API is OpenAI-style SSE:

```bash
curl -N -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query":"Explain ASC 606 in 5 bullets"}'
```

Events: `{"type":"sources", "sources":[…]}`, then streaming `{"type":"delta","text":"…"}`, ending with `{"type":"done"}`.

## LLM providers

`.env` → `LLM_PROVIDER`:

| Provider | Model | Auth | Notes |
|---|---|---|---|
| `ollama` (default) | `gemma4:e2b` / `gemma4:e4b` / `gemma4:26b` / `gemma4:31b` | none | Requires local Ollama daemon |
| `github` | `gpt-4o-mini` | `GITHUB_TOKEN` (scope `models:read`) | Free tier via GitHub Models |

## Model profiles

The four Gemma 4 sizes are exposed as first-class profiles in the UI and for `eval.py`. Each profile has its own `top_k`, `max_context_chars`, `temperature`, and system prompt — smaller models get tighter passages + a terser prompt (see `src/config.py::MODEL_PROFILES`). Default is **`gemma4:e4b`** (balanced). Pull the ones you want:

```powershell
ollama pull gemma4:e2b   # edge, fast
ollama pull gemma4:e4b   # balanced (default)
ollama pull gemma4:26b   # strong local
ollama pull gemma4:31b   # best
```

### Expose a fine-tuned model as a profile

The fine-tune produced by `../Accounting/src/train_unsloth.py` writes GGUF to `../Accounting/models/.../gguf/`. To surface it in this app:

1. `ollama create my-gaap-gemma -f Modelfile` pointing at that GGUF.
2. In `.env`: `OLLAMA_FINETUNED_MODEL=my-gaap-gemma`.

It will appear at the top of the model dropdown (and in `MODEL_PROFILES`) and become the default unless `DEFAULT_MODEL` is set.

## Multi-turn chat

Both the terminal (`src/chat.py`) and web UI maintain conversation history client-side and send it with each `/chat` request. The server passes it through to the LLM alongside the retrieved context. Retrieval still runs only on the latest query — a follow-up like "expand on #2" reuses whatever was retrieved for the previous turn. History is capped to the last 6 turns (`MAX_HISTORY_TURNS` in `src/rag.py`). Switching models or clicking **Clear** (web) / `/reset` (terminal) wipes history.

## Eval harness

`eval/questions.jsonl` has a small canned set (GAAP standards, XBRL tags, SEC filings, plus refusal cases for out-of-scope queries). `src/eval.py` runs each question, scores three things, and writes a report to `eval/reports/<model>-<timestamp>.json`:

| Metric | What it measures |
|---|---|
| `retrieval_hit_rate` | did *any* expected source substring appear in the top-k hits (id / code / company / title / content)? |
| `term_coverage` | fraction of `expected_terms` that appear in the generated answer |
| `refusal_accuracy` | for `should_answer: false` questions, did the model actually refuse (matches one of the `REFUSAL_MARKERS` in `src/guardrails.py`)? |

```powershell
python src/eval.py                                                    # default (gemma4:e4b)
python src/eval.py --model gemma4:31b
python src/eval.py --compare gemma4:e2b gemma4:e4b gemma4:26b gemma4:31b  # side-by-side
python src/eval.py --model gemma4:e4b --limit 3                       # smoke test
```

Add new questions by appending JSONL lines to `eval/questions.jsonl` — each needs `id`, `question`, `expected_sources`, `expected_terms`, `should_answer`.

## Guardrails

`src/guardrails.py` runs three checks around every RAG call:

| Check | When | What it does |
|---|---|---|
| `check_input` | before retrieval | rejects empty queries and caps length at `RAG_MAX_QUERY_CHARS` (default 2000) |
| `check_retrieval` | after retrieval, before LLM | if the top FAISS score is below `RAG_MIN_SCORE` (default **0.35**), short-circuits the LLM call and returns a canned "not in the provided sources" refusal. Sources still flow to the UI so you can see which weak matches were found. |
| `check_groundedness` | after generation | if the answer contains zero `[#N]` citations despite passages being retrieved, prepends (non-streaming) / appends (streaming) a `⚠` warning that the answer may be ungrounded |

Tune via `.env`:

```
RAG_MIN_SCORE=0.35          # bge-small cosine IP; on-topic hits are typically 0.55–0.85
RAG_MAX_QUERY_CHARS=2000
```

The retrieval-threshold guardrail is the single biggest win — it turns the "refuse out-of-corpus questions" requirement from a model-behavior hope into a deterministic gate. The eval's refusal cases (`eval/questions.jsonl`, `should_answer: false`) exercise this path.

## Deploying for testing

Three paths, ordered by setup time. Each assumes you've already built the FAISS index locally (`python src/index_faiss.py`).

### Path 1 — LAN test (5 min)

Bind uvicorn to all interfaces and open the Windows firewall port. Anyone on your network can hit `http://<your-LAN-IP>:8000/`.

```powershell
# Run as administrator (firewall rule is one-time)
New-NetFirewallRule -DisplayName "Accounting-RAG 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private

# Bind to 0.0.0.0 instead of 127.0.0.1
.\.venv\Scripts\python.exe -m uvicorn server:app --host 0.0.0.0 --port 8000 --app-dir src

ipconfig | Select-String "IPv4"   # share http://<that IP>:8000/
```

No TLS, no auth — fine for in-room demo, do not use over WAN/VPN.

### Path 2 — Public HTTPS test URL via Cloudflare Tunnel (15 min)

Your machine still serves; Cloudflare exposes it at a real `https://...` URL. Add **Basic auth** (built-in, opt-in via `RAG_PASS`) before sharing the link.

```powershell
# 1. Set the auth gate
echo "RAG_USER=cfo"           >> .env
echo "RAG_PASS=<strong-pass>" >> .env

# 2. Restart uvicorn (auth middleware reads env on each request)
.\.venv\Scripts\python.exe -m uvicorn server:app --host 127.0.0.1 --port 8000 --app-dir src

# 3. Tunnel
winget install --id Cloudflare.cloudflared
cloudflared tunnel --url http://localhost:8000
# -> share the printed https://*.trycloudflare.com URL
```

Auth is **opt-in**: when `RAG_PASS` is unset the server runs wide-open (current dev behavior). When set, every route except `/health` and the favicons returns 401 without `RAG_USER:RAG_PASS` Basic credentials.

### Path 2.5 — Local Docker test (no TLS, no auth)

Use this to verify the container build + runtime on your dev box before deploying to a real host. Talks to your host's Ollama install via `host.docker.internal`.

```powershell
# Stop any host uvicorn first — both want port 8000
# (the container takes over)
docker compose -f docker-compose.local.yml up --build
```

Open **http://localhost:8000/**. Auth is OFF and TLS is not in the picture — strictly for local validation. To add the auth gate to test that path, set `RAG_PASS=<something>` in `.env` and restart the stack.

### Path 3 — Hosted Docker deployment (~half day)

`Dockerfile` + `docker-compose.yml` bundle the app with **Caddy** for auto-Let's-Encrypt TLS. Default LLM provider is **GitHub Models** (free tier, no GPU). To serve a local Gemma 4 instead, enable the `gpu` profile.

```bash
# On the host (Linux VM with Docker installed):
git clone <your-repo>
cd Accounting-RAG
cp .env.example .env
# Edit .env: set DOMAIN=rag.example.com, EMAIL=you@example.com,
#            RAG_PASS=<strong>, GITHUB_TOKEN=ghp_... (or skip + use --profile gpu)

# Copy the pre-built FAISS index (~1 GB) to ./index/  — do NOT bake it into
# the image. Easiest is rsync from your dev machine:
rsync -avh ../local/Accounting-RAG/index/ ./index/

# Bring it up (CPU-only, GitHub Models)
docker compose up -d --build

# Or with a local Ollama serving Gemma 4 on a GPU host (needs nvidia-docker)
docker compose --profile gpu up -d --build
docker exec ollama ollama pull gemma4:e4b
```

Layout:
- `app` — FastAPI on port 8000 (internal); Basic auth enforced
- `caddy` — TLS termination on 80/443, auto-renews cert for `$DOMAIN`
- `ollama` — only started under `--profile gpu`

The image excludes the index/ directory and the `.env` file — both are mounted/passed at runtime so secrets and the 1 GB index aren't baked in. Edit cycles only re-run the `pip install` layer when `requirements.txt` changes.

## Tuning retrieval

In `.env`:
- `EMBED_MODEL` — swap in `BAAI/bge-base-en-v1.5` (768-dim) for higher quality at ~3× RAM / index size.
- `TOP_K` — number of passages retrieved per query (default 6).
- `RAG_MIN_SCORE` — retrieval guardrail threshold (see above).

## Notes

- The LLM sees the retrieved context with numbered `[#N]` citations and is instructed to answer *only* from that context and say "not in the provided sources" otherwise — reduces hallucination against a dataset where precision matters. The `check_retrieval` guardrail backstops the LLM: even if the model ignores the instruction, an out-of-corpus query never reaches it.
- `index/` is gitignored; it's derived data and regenerates deterministically from the corpus + embedding model.
