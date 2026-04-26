"""
Fine-tune Gemma 4 (via Unsloth) on a role's SFT dataset.

Defaults to gemma-4-E4B-it 4-bit + LoRA, which fits comfortably on a 16 GB GPU.
Override with CLI flags for different sizes (e.g. --base unsloth/gemma-4-E2B-it).

Examples (from g:\\AI-Agents):
    # Single role
    python _scaffold/train_gemma.py --role HR

    # All roles (sequential)
    python _scaffold/train_gemma.py --all

    # Bigger model + more steps
    python _scaffold/train_gemma.py --role Accounting --base unsloth/gemma-4-26B-it --max-steps 600

    # Fall back to Gemma 3 if a Gemma 4 Unsloth repo is unavailable
    python _scaffold/train_gemma.py --role HR --base unsloth/gemma-3-4b-it --chat-template gemma-3
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parent.parent

ROLE_TO_FILE = {
    "Accounting":      "data/train/gaap_sft.jsonl",
    "CMS":             "data/train/cms_sft.jsonl",
    "CustomerSupport": "data/train/customersupport_sft.jsonl",
    "HR":              "data/train/hr_sft.jsonl",
    "Legal":           "data/train/legal_sft.jsonl",
    "Marketing":       "data/train/marketing_sft.jsonl",
    "Sales":           "data/train/sales_sft.jsonl",
    "UI-UX-Designer":  "data/train/ui_ux_designer_sft.jsonl",
}


def _resolve_dataset(role: str) -> Path:
    """Find the SFT JSONL for a role (handles small naming variations)."""
    expected = ROOT / role / ROLE_TO_FILE[role]
    if expected.exists():
        return expected
    # fallback: any *_sft.jsonl in the role's train dir
    train_dir = ROOT / role / "data" / "train"
    if train_dir.exists():
        for p in train_dir.glob("*_sft.jsonl"):
            return p
    raise FileNotFoundError(
        f"No SFT dataset for role '{role}'. Looked for {expected}. "
        f"Run the role's scraper.py + build_dataset.py first."
    )


def _load_jsonl(path: Path) -> List[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def train_one(role: str, args) -> Path:
    # Imports kept inside the function so --help works without GPU stack
    import torch
    from datasets import Dataset
    from unsloth import FastLanguageModel
    from unsloth.chat_templates import get_chat_template
    from trl import SFTTrainer, SFTConfig

    dataset_path = _resolve_dataset(role)
    rows = _load_jsonl(dataset_path)
    print(f"[{role}] {len(rows)} samples from {dataset_path}")

    base_slug = args.base.rsplit("/", 1)[-1].lower()
    out_dir = ROOT / role / "models" / f"{base_slug}-{role.lower()}"
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[{role}] loading base model {args.base} ({'4bit' if args.load_in_4bit else 'bf16'})")
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=args.base,
        max_seq_length=args.max_seq_len,
        load_in_4bit=args.load_in_4bit,
        dtype=None,
    )
    try:
        tokenizer = get_chat_template(tokenizer, chat_template=args.chat_template)
    except Exception as e:
        print(f"[{role}] chat template {args.chat_template!r} unavailable "
              f"({e}); falling back to 'gemma-3'")
        tokenizer = get_chat_template(tokenizer, chat_template="gemma-3")

    model = FastLanguageModel.get_peft_model(
        model,
        r=args.lora_r,
        lora_alpha=args.lora_alpha,
        lora_dropout=0.0,
        bias="none",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                        "gate_proj", "up_proj", "down_proj"],
        use_gradient_checkpointing="unsloth",
        random_state=42,
    )

    def to_text(example):
        msgs = example["conversations"]
        text = tokenizer.apply_chat_template(
            msgs, tokenize=False, add_generation_prompt=False
        )
        return {"text": text}

    ds = Dataset.from_list(rows).map(to_text, remove_columns=["conversations"])

    sft_config = SFTConfig(
        output_dir=str(out_dir / "checkpoints"),
        per_device_train_batch_size=args.batch_size,
        gradient_accumulation_steps=args.grad_accum,
        warmup_ratio=0.03,
        num_train_epochs=args.epochs if args.max_steps <= 0 else 1,
        max_steps=args.max_steps if args.max_steps > 0 else -1,
        learning_rate=args.lr,
        logging_steps=10,
        save_steps=200,
        save_total_limit=2,
        optim="adamw_8bit",
        weight_decay=0.01,
        lr_scheduler_type="linear",
        seed=42,
        report_to="none",
        bf16=torch.cuda.is_bf16_supported(),
        fp16=not torch.cuda.is_bf16_supported(),
        dataset_text_field="text",
        max_seq_length=args.max_seq_len,
        packing=False,
    )

    trainer = SFTTrainer(
        model=model,
        tokenizer=tokenizer,
        train_dataset=ds,
        args=sft_config,
    )
    trainer.train()

    print(f"[{role}] saving LoRA adapter -> {out_dir}")
    model.save_pretrained(str(out_dir))
    tokenizer.save_pretrained(str(out_dir))

    if args.save_merged:
        merged = out_dir.with_name(out_dir.name + "-merged")
        print(f"[{role}] saving merged 16-bit weights -> {merged}")
        model.save_pretrained_merged(str(merged), tokenizer, save_method="merged_16bit")

    if args.save_gguf:
        gguf = out_dir.with_name(out_dir.name + "-gguf")
        print(f"[{role}] exporting GGUF (q4_k_m) -> {gguf}")
        model.save_pretrained_gguf(str(gguf), tokenizer, quantization_method="q4_k_m")

    return out_dir


def main():
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--role", choices=list(ROLE_TO_FILE.keys()))
    g.add_argument("--all", action="store_true", help="Train every role sequentially.")
    p.add_argument("--base", default="unsloth/gemma-4-E4B-it",
                   help="HF model id, e.g. unsloth/gemma-4-E2B-it / E4B / 26B / 31B. "
                        "Falls back to Gemma 3 IDs if needed.")
    p.add_argument("--chat-template", default="gemma-4",
                   help="Unsloth chat template key (default gemma-4; use gemma-3 "
                        "for Gemma 3 bases).")
    p.add_argument("--max-seq-len", type=int, default=2048)
    p.add_argument("--load-in-4bit", action="store_true", default=True)
    p.add_argument("--no-4bit", dest="load_in_4bit", action="store_false")
    p.add_argument("--lora-r", type=int, default=16)
    p.add_argument("--lora-alpha", type=int, default=16)
    p.add_argument("--epochs", type=int, default=2)
    p.add_argument("--max-steps", type=int, default=-1,
                   help="If > 0, overrides --epochs.")
    p.add_argument("--batch-size", type=int, default=2)
    p.add_argument("--grad-accum", type=int, default=4)
    p.add_argument("--lr", type=float, default=2e-4)
    p.add_argument("--save-merged", action="store_true",
                   help="Also save merged 16-bit weights for vLLM/TGI.")
    p.add_argument("--save-gguf", action="store_true",
                   help="Also export q4_k_m GGUF for llama.cpp / Ollama / LM Studio.")
    args = p.parse_args()

    roles = list(ROLE_TO_FILE.keys()) if args.all else [args.role]
    for r in roles:
        try:
            train_one(r, args)
        except Exception as e:
            print(f"[{r}] FAILED: {e}")


if __name__ == "__main__":
    main()
