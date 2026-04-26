# Accounting-RAG-DotNet

.NET 10 reimplementation of the sibling Python `Accounting-RAG` project — same RAG pipeline over the GAAP & SEC Compliance dataset (470,151 docs), but on a production-shaped .NET stack with persistent conversations, audit log, and real authentication.

## Stack

| Layer | Choice |
|---|---|
| Backend | ASP.NET Core .NET 10, minimal APIs, SSE streaming |
| ORM | EF Core 10 |
| Vector store | PostgreSQL 16 + pgvector (HNSW) |
| Embeddings | Ollama `mxbai-embed-large` (1024d, cosine) |
| LLM | Ollama Gemma 4 (`gemma4:e4b` default) via `Microsoft.Extensions.AI.IChatClient` |
| Auth | ASP.NET Core Identity (Phase 4) |
| Frontend | Blazor WASM + Tailwind CSS v4 (Phase 3) |
| Eval | xUnit-based eval CLI (Phase 5) |
| Container | Docker Compose, Caddy for TLS (Phase 5) |

## Solution layout

```
Accounting-RAG-DotNet/
├── Directory.Build.props        shared TFM, nullable, CPM
├── Directory.Packages.props     central package versions
├── global.json                  pin to .NET 10 SDK
├── src/
│   ├── AccountingRag.Shared/    DTOs (ChatRequest, ChatChunk, SourceDto, ModelProfileDto)
│   ├── AccountingRag.Core/      Domain + abstractions + services
│   │   ├── Models/              Hit, ModelProfile, GuardrailResult
│   │   ├── Abstractions/        IRetriever, IGuardrails, IRagChatService
│   │   └── Services/            Guardrails, ModelProfileRegistry, PassageQuality, RagChatService
│   ├── AccountingRag.Data/      EF Core + pgvector
│   │   ├── Entities/            Document
│   │   ├── Retrieval/           PgVectorRetriever (raw-SQL <=> cosine search)
│   │   ├── AccountingRagDbContext.cs
│   │   └── DataExtensions.cs    AddAccountingRagDb DI helper
│   ├── AccountingRag.Indexer/   CLI: JSONL → embed → upsert
│   └── AccountingRag.Api/       Minimal APIs: /health, /models, /chat (SSE)
└── tests/                       (Phase 5)
```

## Status

- [x] **Phase 1 — Foundation.** Solution, projects, EF schema, Indexer CLI.
- [x] **Phase 2 — RAG core.** Retriever, guardrails, chat service, SSE endpoint.
- [x] **Phase 3 — Blazor WASM + Tailwind UI.** Streaming chat, citations, source cards (deferred + cited-only render), theme switch (light/dark/system, FOUC-prevented), CFO suggestion pills, "Nothing found" panel for refusals, XBRL tag humanization (streaming-safe).
- [x] **Phase 4 — Identity + persistent conversations + audit log.** Cookie auth via `MapIdentityApi<AppUser>()`, login/register/logout UI, `Conversation` + `ConversationTurn` + `AuditEntry` tables, `[Authorize]`-gated `/chat`, every call logged to audit.
- [x] **Phase 5 — Eval harness + Docker Compose.** In-process eval CLI with `--model` / `--compare` / `--limit`, JSON reports under `eval/reports/`. Dockerfile + `docker-compose.local.yml` (postgres + app, host Ollama) + `docker-compose.yml` with `gpu` and `tls` profiles.

## Prerequisites

- .NET 10 SDK (`dotnet --list-sdks` should show 10.0.x)
- PostgreSQL 16+ with the `vector` extension installed
- Ollama running locally with both `mxbai-embed-large` and `gemma4:e4b` pulled:
  ```
  ollama pull mxbai-embed-large
  ollama pull gemma4:e4b
  ```
- The sibling `Accounting/asc/all_documents.jsonl` corpus file (470k JSONL records)

## Build + run

```powershell
# from the project root
dotnet build

# 1. Index the corpus (one-time, ~30 min on CUDA, hours on CPU)
$env:POSTGRES_CONNECTION = "Host=localhost;Port=5432;Database=accountingrag;Username=postgres;Password=postgres"
dotnet run --project src/AccountingRag.Indexer -- --limit 1000   # smoke test first
dotnet run --project src/AccountingRag.Indexer                   # full 470k

# 2. Run the API
dotnet run --project src/AccountingRag.Api
# -> listens on http://localhost:5273 (or whatever launchSettings says)

# 3. Hit it
curl http://localhost:5273/health
curl http://localhost:5273/models
curl -N -X POST http://localhost:5273/chat \
  -H "Content-Type: application/json" \
  -d '{"query":"What is the core principle of ASC 606?"}'
```

## Configuration

`appsettings.json` provides defaults; environment variables override:

| Var | Default | Purpose |
|---|---|---|
| `POSTGRES_CONNECTION` | `Host=localhost;Port=5432;Database=accountingrag;Username=postgres;Password=postgres` | EF Core connection string |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama HTTP endpoint |
| `EMBED_MODEL` | `mxbai-embed-large` | 1024d embedding model |
| `OLLAMA_FINETUNED_MODEL` | _(unset)_ | If set, prepends a fine-tuned profile + makes it default |
| `DEFAULT_MODEL` | _(unset)_ | Override the default profile key |
| `RAG_MIN_SCORE` | `0.35` | Retrieval guardrail threshold (cosine similarity) |
| `RAG_MAX_QUERY_CHARS` | `2000` | Input guardrail cap |

## Architectural notes

- **Vector dimensionality is 1024** (mxbai-embed-large). The Python sibling uses bge-small (384d). Both apps share the source JSONL corpus but **maintain independent indexes** — Python in FAISS, .NET in pgvector. Reindex either independently.
- **`PgVectorRetriever` over-fetches `k * 6`** (capped at 60) and applies `PassageQuality.IsLowValue` to drop the bulk of XBRL tags whose only "documentation" is `No documentation available`. Same approach as the Python `_is_low_value`.
- **Three guardrails** run on every chat call (input → retrieval → groundedness), in lockstep with `Accounting-RAG/src/guardrails.py`. Refusal markers are duplicated in C# (kept in sync manually).
- **HNSW vector index** (`vector_cosine_ops`) is created in raw SQL by the Indexer the first time it runs — EF doesn't yet model HNSW operator classes natively.
- **SSE event shape** matches the Python server: `{type: "sources", model, topK, sources}` first, any number of `{type: "delta", text}` events, terminated by exactly one `{type: "done"}`. Field names use camelCase JSON.

## Eval harness

`eval/questions.jsonl` is the same canon as the Python sibling (20 CFO-voiced questions: standards / tags / filings + 8 refusal cases). The C# eval CLI runs in-process — it constructs the same DI graph as the API, so it doesn't need the API host running.

```powershell
# Default model (gemma4:e4b unless DEFAULT_MODEL is set)
dotnet run --project src/AccountingRag.Eval

# Specific model
dotnet run --project src/AccountingRag.Eval -- --model gemma4:26b

# Side-by-side comparison
dotnet run --project src/AccountingRag.Eval -- --compare gemma4:e2b gemma4:e4b gemma4:26b

# Smoke test
dotnet run --project src/AccountingRag.Eval -- --limit 3
```

Each run prints a per-question `[RTF]` mark (Retrieval / Terms / Refusal-handled) plus a summary block. Reports land in `eval/reports/<model>-<timestamp>.json` with full per-question detail (retrieved sources, full answer, latency).

## Docker

| File | When to use |
|---|---|
| `Dockerfile` | Multi-stage build of the API container (publishes the WASM client into the same `wwwroot`, single host serves both) |
| `docker-compose.local.yml` | Local test: postgres + app, talks to your **host's Ollama** via `host.docker.internal` |
| `docker-compose.yml` | Hosted deployment with **`--profile gpu`** (in-container Ollama) and **`--profile tls`** (Caddy front for auto Let's Encrypt). Required env: `POSTGRES_PASSWORD`, plus `DOMAIN` + `EMAIL` for tls |
| `Caddyfile` | Reverse proxy with `flush_interval -1` so SSE tokens stream live |

```powershell
# Local test
docker compose -f docker-compose.local.yml up --build

# Then index the corpus (one-time):
$env:POSTGRES_CONNECTION = "Host=localhost;Port=5432;Database=accountingrag;Username=postgres;Password=postgres"
dotnet run --project src/AccountingRag.Indexer -- --limit 1000   # smoke first

# Production-ish
docker compose --profile gpu --profile tls up -d --build
```

Open **http://localhost:8080/** for the local stack.

## Why mxbai-embed-large over bge-small

mxbai-embed-large produces 1024d vectors versus bge-small's 384d — **2.6x storage** but materially better retrieval quality on dense GAAP/SEC text (especially the long-tail XBRL tags). The Python sibling is on bge-small for compatibility with its existing FAISS index; the .NET project is greenfield, so we took the upgrade.
