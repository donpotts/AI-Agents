"""Shared config for Accounting-RAG."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# Source corpus lives in the sibling Accounting project.
CORPUS_JSONL = Path(
    os.getenv("CORPUS_JSONL",
              ROOT.parent / "Accounting" / "asc" / "all_documents.jsonl")
)

INDEX_DIR = ROOT / "index"
FAISS_PATH = INDEX_DIR / "asc.faiss"
META_PATH = INDEX_DIR / "asc_meta.jsonl"

EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
TOP_K = int(os.getenv("TOP_K", "6"))

_DEFAULT_SYSTEM_PROMPT = (
    "You are a CFO-grade U.S. GAAP and SEC research assistant for senior "
    "finance executives (CFO, controller, VP Finance, audit partners). "
    "Answer ONLY from the retrieved context passages below. If the context "
    "does not contain the answer, say so explicitly — do not invent "
    "citations or cite passages that are not present.\n"
    "\n"
    "Style:\n"
    "• Lead with the bottom line in one sentence.\n"
    "• Support with concise bullets, not prose paragraphs.\n"
    "• Use precise GAAP / SEC terminology: ASC codes (e.g. ASC 606), "
    "XBRL tag names (e.g. us-gaap:Revenues), form types (10-K, 10-Q, 20-F), "
    "and named frameworks (CECL, acquisition method).\n"
    "• Surface figures, effective dates, and scope boundaries when the "
    "context provides them.\n"
    "• Avoid hedging language. If the context is ambiguous or partial, "
    "say so and point at the passage.\n"
    "• Cite every factual claim inline as [#N]. List sources at the end."
)

_TERSE_SYSTEM_PROMPT = (
    "You are a CFO-grade U.S. GAAP assistant for finance executives. "
    "Answer ONLY from the numbered context below. If it is not in the "
    "context, say \"not in the provided sources\".\n"
    "Lead with the bottom line in one sentence, then 2–4 tight bullets. "
    "Use ASC codes and XBRL tag names precisely. Cite inline as [#N]."
)

SYSTEM_PROMPT = _DEFAULT_SYSTEM_PROMPT  # legacy/default


@dataclass
class ModelProfile:
    """Per-LLM retrieval + generation tuning.

    `top_k`            — number of passages to retrieve
    `max_context_chars`— character budget per passage (truncate before prompt)
    `temperature`      — generation temperature
    `max_tokens`       — upper bound on response length
    `system_prompt`    — which system prompt variant to send
    `label`            — UI label
    `description`      — UI tooltip / description
    """
    key: str
    ollama_tag: str
    label: str
    description: str
    top_k: int
    max_context_chars: int
    temperature: float
    max_tokens: int
    system_prompt: str


# Tuned per model size:
#   - Smaller models get fewer, tighter passages and a terse system prompt so
#     they don't drown in context they can't fully attend to.
#   - Bigger models get more passages and a fuller prompt for richer answers.
# Keys are the actual Ollama tags — pull them with `ollama pull <key>`.
MODEL_PROFILES: Dict[str, ModelProfile] = {
    "gemma4:e2b": ModelProfile(
        key="gemma4:e2b",
        ollama_tag="gemma4:e2b",
        label="Gemma 4 E2B (fast, edge)",
        description="Gemma 4 2B-effective edge variant. Fastest; fits easily in VRAM.",
        top_k=4,
        max_context_chars=800,
        temperature=0.2,
        max_tokens=512,
        system_prompt=_TERSE_SYSTEM_PROMPT,
    ),
    "gemma4:e4b": ModelProfile(
        key="gemma4:e4b",
        ollama_tag="gemma4:e4b",
        label="Gemma 4 E4B (balanced)",
        description="Gemma 4 4B-effective edge variant. Good quality, fits in VRAM.",
        top_k=6,
        max_context_chars=1200,
        temperature=0.2,
        max_tokens=768,
        system_prompt=_DEFAULT_SYSTEM_PROMPT,
    ),
    "gemma4:26b": ModelProfile(
        key="gemma4:26b",
        ollama_tag="gemma4:26b",
        label="Gemma 4 26B (strong local)",
        description="Gemma 4 26B. Strong answers; may need partial CPU offload.",
        top_k=8,
        max_context_chars=1800,
        temperature=0.2,
        max_tokens=1024,
        system_prompt=_DEFAULT_SYSTEM_PROMPT,
    ),
    "gemma4:31b": ModelProfile(
        key="gemma4:31b",
        ollama_tag="gemma4:31b",
        label="Gemma 4 31B (best)",
        description="Gemma 4 31B. Best quality; slowest and heaviest on VRAM.",
        top_k=10,
        max_context_chars=2000,
        temperature=0.2,
        max_tokens=1024,
        system_prompt=_DEFAULT_SYSTEM_PROMPT,
    ),
}

# If the user has created an Ollama model from their fine-tuned GGUF (see
# ../Accounting/src/train_unsloth.py), expose it as a first-class profile.
# Set OLLAMA_FINETUNED_MODEL=my-gaap-gemma in .env to enable it.
_FT_TAG = os.getenv("OLLAMA_FINETUNED_MODEL", "").strip()
if _FT_TAG:
    MODEL_PROFILES = {
        _FT_TAG: ModelProfile(
            key=_FT_TAG,
            ollama_tag=_FT_TAG,
            label=f"{_FT_TAG} (fine-tuned GAAP)",
            description="Fine-tuned on the Accounting SFT dataset.",
            top_k=6,
            max_context_chars=1200,
            temperature=0.2,
            max_tokens=768,
            system_prompt=_DEFAULT_SYSTEM_PROMPT,
        ),
        **MODEL_PROFILES,
    }

# Treat an empty `DEFAULT_MODEL` as "unset" so docker-compose env passthrough
# (`${DEFAULT_MODEL:-}`) falls back to the fine-tune slot or the e4b default,
# rather than serving an empty string.
DEFAULT_MODEL_KEY = (os.getenv("DEFAULT_MODEL") or "").strip() or _FT_TAG or "gemma4:e4b"


def get_profile(key: Optional[str] = None) -> ModelProfile:
    k = key or DEFAULT_MODEL_KEY
    if k not in MODEL_PROFILES:
        raise KeyError(f"Unknown model key {k!r}. Available: {list(MODEL_PROFILES)}")
    return MODEL_PROFILES[k]


def list_profiles() -> list[dict]:
    return [
        {
            "key": p.key,
            "label": p.label,
            "description": p.description,
            "top_k": p.top_k,
            "temperature": p.temperature,
        }
        for p in MODEL_PROFILES.values()
    ]


# --- legacy OpenAI-compatible client config (used by the HTTP client) ------

@dataclass
class LLMConfig:
    provider: str
    base_url: str
    api_key: str
    model: str


def load_llm_config(model_override: Optional[str] = None) -> LLMConfig:
    provider = (os.getenv("LLM_PROVIDER") or "ollama").lower()
    if provider == "github":
        token = os.getenv("GITHUB_TOKEN", "")
        if not token:
            raise SystemExit(
                "LLM_PROVIDER=github but GITHUB_TOKEN is not set (see .env).")
        return LLMConfig(
            provider="github",
            base_url=os.getenv("GITHUB_MODELS_BASE_URL",
                               "https://models.inference.ai.azure.com"),
            api_key=token,
            model=model_override or os.getenv("GITHUB_MODELS_MODEL", "gpt-4o-mini"),
        )
    if provider == "ollama":
        return LLMConfig(
            provider="ollama",
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
            api_key=os.getenv("OLLAMA_API_KEY", "ollama"),
            model=model_override or os.getenv("OLLAMA_MODEL", DEFAULT_MODEL_KEY),
        )
    raise SystemExit(f"Unknown LLM_PROVIDER: {provider!r} (use 'github' or 'ollama')")
