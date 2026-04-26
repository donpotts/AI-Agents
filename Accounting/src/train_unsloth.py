"""
Local LoRA fine-tune of Gemma 4 E4B on the Accounting AI Agent dataset using
Unsloth.

Usage (Windows, from the project root, with the .venv activated and the
unsloth extras installed — see requirements.txt):

    python src/train_unsloth.py

This loads `data/train/accounting_sft.jsonl` (ShareGPT-style conversations),
applies the Gemma chat template, trains a LoRA adapter, and saves the merged
model plus a GGUF export ready for Ollama.

Swap MODEL_NAME to a different Unsloth Gemma build for more/less capacity:
    unsloth/gemma-4-E4B-it    (default — 4B effective, balanced)
    unsloth/gemma-4-E2B-it    (2B effective, fastest)
    unsloth/gemma-4-26B-it    (26B, needs more VRAM)
    unsloth/gemma-4-31B-it    (31B, biggest)
    unsloth/gemma-3-4b-it     (classic Gemma 3 4B-IT fallback)

If the `unsloth/gemma-4-*` repos are not yet published on your Unsloth
version, swap MODEL_NAME to a Gemma 3 build and CHAT_TEMPLATE to "gemma-3".
"""
from __future__ import annotations

import json
from pathlib import Path

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
SFT_PATH = ROOT / "data" / "train" / "accounting_sft.jsonl"
OUT_DIR = ROOT / "models" / "gemma-4-e4b-accounting"
OUT_DIR.mkdir(parents=True, exist_ok=True)

MODEL_NAME = "unsloth/gemma-4-E4B-it"
CHAT_TEMPLATE = "gemma-4"          # Unsloth template key; "gemma-3" is a fallback
MAX_SEQ_LENGTH = 2048
LOAD_IN_4BIT = True                # QLoRA
NUM_EPOCHS = 2
BATCH_SIZE = 2
GRAD_ACCUM = 4
LEARNING_RATE = 2e-4
WARMUP_RATIO = 0.03

# ---------------------------------------------------------------------------
# Guardrails before we import heavy deps
# ---------------------------------------------------------------------------

if not SFT_PATH.exists():
    raise SystemExit(
        f"Training file not found: {SFT_PATH}\n"
        "Run:  python src/build_asc_dataset.py  &&  python src/merge_datasets.py"
    )

# ---------------------------------------------------------------------------
# Load model + tokenizer
# ---------------------------------------------------------------------------

from unsloth import FastLanguageModel       # noqa: E402
from unsloth.chat_templates import get_chat_template  # noqa: E402
from datasets import load_dataset           # noqa: E402
from trl import SFTTrainer, SFTConfig       # noqa: E402

print(f"Loading base model: {MODEL_NAME}")
model, tokenizer = FastLanguageModel.from_pretrained(
    model_name=MODEL_NAME,
    max_seq_length=MAX_SEQ_LENGTH,
    load_in_4bit=LOAD_IN_4BIT,
    dtype=None,
)

try:
    tokenizer = get_chat_template(tokenizer, chat_template=CHAT_TEMPLATE)
except Exception as e:
    print(f"Chat template {CHAT_TEMPLATE!r} unavailable ({e}); "
          f"falling back to 'gemma-3'")
    tokenizer = get_chat_template(tokenizer, chat_template="gemma-3")

model = FastLanguageModel.get_peft_model(
    model,
    r=16,
    target_modules=[
        "q_proj", "k_proj", "v_proj", "o_proj",
        "gate_proj", "up_proj", "down_proj",
    ],
    lora_alpha=16,
    lora_dropout=0.0,
    bias="none",
    use_gradient_checkpointing="unsloth",
    random_state=42,
    use_rslora=False,
    loftq_config=None,
)

# ---------------------------------------------------------------------------
# Dataset — our SFT JSONL uses the ShareGPT-style `conversations` field,
# which Unsloth / TRL can consume directly after chat-template formatting.
# ---------------------------------------------------------------------------

print(f"Loading SFT data: {SFT_PATH}")
ds = load_dataset("json", data_files=str(SFT_PATH), split="train")

def _format(example):
    convo = example["conversations"]
    example["text"] = tokenizer.apply_chat_template(
        convo, tokenize=False, add_generation_prompt=False,
    )
    return example

ds = ds.map(_format, desc="Applying chat template")
print(f"Dataset rows: {len(ds):,}")
print("Sample formatted text (first 500 chars):")
print(ds[0]["text"][:500])
print("...")

# ---------------------------------------------------------------------------
# Trainer
# ---------------------------------------------------------------------------

trainer = SFTTrainer(
    model=model,
    tokenizer=tokenizer,
    train_dataset=ds,
    dataset_text_field="text",
    max_seq_length=MAX_SEQ_LENGTH,
    packing=False,
    args=SFTConfig(
        output_dir=str(OUT_DIR / "checkpoints"),
        per_device_train_batch_size=BATCH_SIZE,
        gradient_accumulation_steps=GRAD_ACCUM,
        num_train_epochs=NUM_EPOCHS,
        learning_rate=LEARNING_RATE,
        warmup_ratio=WARMUP_RATIO,
        logging_steps=25,
        save_steps=500,
        save_total_limit=2,
        optim="adamw_8bit",
        weight_decay=0.01,
        lr_scheduler_type="cosine",
        seed=42,
        bf16=True,
        fp16=False,
        report_to="none",
    ),
)

print("Starting training...")
trainer.train()

# ---------------------------------------------------------------------------
# Save artifacts
# ---------------------------------------------------------------------------

lora_dir = OUT_DIR / "lora"
merged_dir = OUT_DIR / "merged-16bit"
gguf_dir = OUT_DIR / "gguf"

print(f"Saving LoRA adapter -> {lora_dir}")
model.save_pretrained(str(lora_dir))
tokenizer.save_pretrained(str(lora_dir))

print(f"Saving merged 16-bit model -> {merged_dir}")
model.save_pretrained_merged(str(merged_dir), tokenizer, save_method="merged_16bit")

try:
    print(f"Exporting GGUF (Q4_K_M) -> {gguf_dir}")
    model.save_pretrained_gguf(str(gguf_dir), tokenizer, quantization_method="q4_k_m")
except Exception as e:
    print(f"GGUF export skipped: {e}")

print("\nDone. Artifacts:")
for p in (lora_dir, merged_dir, gguf_dir):
    if p.exists():
        print(f"  {p}")

# Minimal smoke test
print("\n--- sanity generation ---")
from transformers import TextStreamer  # noqa: E402
FastLanguageModel.for_inference(model)
messages = [
    {"role": "system", "content":
        "You are a meticulous U.S. GAAP and accounting-standards assistant."},
    {"role": "user", "content": "Explain ASC 606 in five bullet points."},
]
inputs = tokenizer.apply_chat_template(
    messages, tokenize=True, add_generation_prompt=True, return_tensors="pt",
).to(model.device)
_ = model.generate(inputs, max_new_tokens=256, streamer=TextStreamer(tokenizer))
