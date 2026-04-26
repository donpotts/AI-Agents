# Accounting AI Agent — Training Pipeline

End-to-end pipeline for training a small, local Gemma model on U.S. GAAP /
SEC / accounting-standards content.

There are **two data sources** that feed one unified SFT dataset:

1. **Scraped standard-setter sites** (FASB, GASB, AICPA, IFRS, SEC, PCAOB,
   IRS, Journal of Accountancy, CPA Journal) via Playwright + `trafilatura`.
   → `src/scraper.py` → `src/build_dataset.py`.
2. **HuggingFace *GAAP & SEC Compliance Dataset*** (470k XBRL tags, SEC
   filings, ASC standard summaries) already on disk at
   `asc/all_documents.jsonl`.
   → `src/build_asc_dataset.py`.

Both emit the same schema (`conversations[]` + `{instruction,input,output}`)
so they can be merged and handed directly to Unsloth.

## Setup

```powershell
cd g:\AI-Agents\Accounting
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
```

For the local Unsloth fine-tune you also need PyTorch + Unsloth — see the
commented block at the bottom of `requirements.txt`. A separate venv is
recommended so the heavy CUDA deps don't collide with the scraper.

## Build the training data

```powershell
# (a) 500 samples from scraped sites
python src/scraper.py
python src/build_dataset.py

# (b) ~20,000 balanced samples from the ASC corpus
python src/build_asc_dataset.py

# (c) Merge + dedup both into the final training files
python src/merge_datasets.py
```

## Outputs

| File | Format | Produced by |
|---|---|---|
| `data/train/gaap_sft.jsonl`         | ShareGPT `conversations[]`            | `build_dataset.py` |
| `data/train/gaap_alpaca.jsonl`      | `{instruction,input,output}`          | `build_dataset.py` |
| `data/train/asc_sft.jsonl`          | ShareGPT `conversations[]`            | `build_asc_dataset.py` |
| `data/train/asc_alpaca.jsonl`       | `{instruction,input,output}`          | `build_asc_dataset.py` |
| `data/train/accounting_sft.jsonl`   | **Unsloth SFT input** (ShareGPT)      | `merge_datasets.py` |
| `data/train/accounting_alpaca.jsonl`| **Unsloth Alpaca input**              | `merge_datasets.py` |

Every training record has a `system` / `user` / `assistant` triple — that's
what `build_asc_dataset.py` adds on top of the raw `{id, content, metadata}`
in `asc/all_documents.jsonl`, so Unsloth's dataset loader has the columns
it expects.

## Train Gemma locally with Unsloth

```powershell
python src/train_unsloth.py
```

Defaults in `src/train_unsloth.py`:

- Base: **`unsloth/gemma-3n-E2B-it`** (Gemma 3n, ≈ 2B effective parameters).
  Edit `MODEL_NAME` to use `gemma-3n-E4B-it`, `gemma-3-4b-it`, a Gemma 4
  Unsloth checkpoint when available, etc.
- QLoRA, r=16, 2 epochs, seq len 2048.
- Saves LoRA adapter, merged 16-bit weights, and a Q4_K_M GGUF under
  `models/gemma-3n-e2b-accounting/`.

> Note: serving this fine-tune via Ollama is separate from the Gemma 4 base
> models (`gemma4:e2b`/`e4b`/`26b`/`31b`) that `Accounting-RAG` pulls. After
> training, `ollama create my-gaap-gemma -f Modelfile` against the produced
> GGUF and set `OLLAMA_FINETUNED_MODEL=my-gaap-gemma` in `Accounting-RAG/.env`.

## Tuning the corpora

- **Scraper**: add/remove sites in `src/sources.py`; raise `max_articles`.
- **ASC builder**: `python src/build_asc_dataset.py --help` — adjust
  `--max-samples`, `--xbrl-quota`, `--sec-quota`, `--per-category-cap`.
- **Scraped builder**: adjust `TARGET_SAMPLES` in `src/build_dataset.py`.

## Notes / compliance

- The scraper uses a descriptive User-Agent, respects per-source caps, and
  is incremental (existing files skipped).
- The ASC corpus was assembled from public XBRL taxonomy, public SEC
  EDGAR filings, and FASB standard summaries. Review each source's terms
  before redistributing any derived model.
