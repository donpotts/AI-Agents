# Legal Training-Data Pipeline

Playwright-based scraper for U.S. legal research and case law sources, with extracted text
turned into **500 high-quality samples in Unsloth-ready JSONL** for
fine-tuning Gemma (e.g. `gemma-3-4b-it`, `gemma-3n-E4B-it`, `gemma-3n-E2B-it`).

## Sources
- **SCOTUSblog** — https://www.scotusblog.com
- **ABAJournal** — https://www.abajournal.com
- **JustiaNews** — https://news.justia.com
- **CornellLII** — https://www.law.cornell.edu

## Setup
```powershell
cd g:\AI-Agents\Legal
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
```

## Run
```powershell
python src/scraper.py        # writes data/raw/<source>/*.json
python src/build_dataset.py  # writes data/train/legal_*.jsonl
```

## Outputs
- `data/train/legal_sft.jsonl`    — ShareGPT / `conversations` format for Unsloth
- `data/train/legal_alpaca.jsonl` — Alpaca `instruction/input/output` format

## Load in Unsloth Studio
Point the dataset loader at one of the JSONL files, pick a Gemma base
(`unsloth/gemma-3-4b-it`, `unsloth/gemma-3n-E4B-it`, etc.), choose the
matching template (ShareGPT or Alpaca), and train.

Every sample carries `source_url` for traceability; assistant outputs are
extracted from source text, not invented.
