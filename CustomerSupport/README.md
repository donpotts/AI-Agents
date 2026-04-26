# CustomerSupport Training-Data Pipeline

Playwright-based scraper for customer support and customer experience (CX) sources, with extracted text
turned into **500 high-quality samples in Unsloth-ready JSONL** for
fine-tuning Gemma (e.g. `gemma-3-4b-it`, `gemma-3n-E4B-it`, `gemma-3n-E2B-it`).

## Sources
- **Zendesk** — https://www.zendesk.com
- **Intercom** — https://www.intercom.com
- **HelpScout** — https://www.helpscout.com
- **Freshworks** — https://www.freshworks.com
- **HubSpotService** — https://blog.hubspot.com

## Setup
```powershell
cd g:\AI-Agents\CustomerSupport
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
```

## Run
```powershell
python src/scraper.py        # writes data/raw/<source>/*.json
python src/build_dataset.py  # writes data/train/customersupport_*.jsonl
```

## Outputs
- `data/train/customersupport_sft.jsonl`    — ShareGPT / `conversations` format for Unsloth
- `data/train/customersupport_alpaca.jsonl` — Alpaca `instruction/input/output` format

## Load in Unsloth Studio
Point the dataset loader at one of the JSONL files, pick a Gemma base
(`unsloth/gemma-3-4b-it`, `unsloth/gemma-3n-E4B-it`, etc.), choose the
matching template (ShareGPT or Alpaca), and train.

Every sample carries `source_url` for traceability; assistant outputs are
extracted from source text, not invented.
