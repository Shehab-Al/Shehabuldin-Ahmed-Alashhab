"""S4 - LoRA fine-tuning of an open-weight LLM with a CEFR control prefix (Section 3.3-3.4).

Base model : Qwen/Qwen2.5-1.5B-Instruct (fits a free Colab T4 GPU)
Data       : all OneStopEnglish train pairs (gold A2/B1 labels)
             + a level-balanced sample of WikiLarge train pairs (classifier labels, incl. B2)
Control    : the target level is written into the prompt ("Target level: A2")
Loss       : on the answer tokens only (prompt tokens are masked with -100)
"""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
SYSTEM = ("You simplify English texts for non-native readers. Rewrite the text for the given CEFR "
          "level. Keep all important information and do not add facts. Output only the rewritten text.")


def messages(text: str, level: str) -> list[dict]:
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Target level: {level}\nText: {text}"}]


# ----------------------------------------------------------------------------- data
def build_training_set(wiki_per_level: int = 1500, max_words: int = 50, seed: int = 42) -> list[dict]:
    rows = [json.loads(l) for l in (ROOT / "data" / "processed" / "train.jsonl").open(encoding="utf-8")]
    ok = [r for r in rows if len(r["source"].split()) <= max_words and r["level"]]
    ose = [r for r in ok if r["dataset"] == "onestopenglish"]
    rnd = random.Random(seed)
    wiki = []
    for lvl in ("A2", "B1", "B2"):
        pool = [r for r in ok if r["dataset"] == "wikilarge" and r["level"] == lvl]
        wiki += rnd.sample(pool, min(wiki_per_level, len(pool)))
    data = [{"source": r["source"], "target": r["target"], "level": r["level"], "dataset": r["dataset"]}
            for r in ose + wiki]
    rnd.shuffle(data)
    return data


def encode(tokenizer, ex: dict, max_len: int = 256) -> dict:
    prompt = tokenizer.apply_chat_template(messages(ex["source"], ex["level"]),
                                           tokenize=False, add_generation_prompt=True)
    p_ids = tokenizer(prompt, add_special_tokens=False)["input_ids"]
    t_ids = tokenizer(ex["target"] + tokenizer.eos_token, add_special_tokens=False)["input_ids"]
    ids = (p_ids + t_ids)[:max_len]
    labels = ([-100] * len(p_ids) + t_ids)[:max_len]
    return {"input_ids": ids, "labels": labels}


class Collator:
    def __init__(self, pad_id: int):
        self.pad_id = pad_id

    def __call__(self, batch):
        import torch
        n = max(len(b["input_ids"]) for b in batch)
        ids = [b["input_ids"] + [self.pad_id] * (n - len(b["input_ids"])) for b in batch]
        lab = [b["labels"] + [-100] * (n - len(b["labels"])) for b in batch]
        att = [[1] * len(b["input_ids"]) + [0] * (n - len(b["input_ids"])) for b in batch]
        return {"input_ids": torch.tensor(ids), "labels": torch.tensor(lab), "attention_mask": torch.tensor(att)}


# ---------------------------------------------------------------------------- train
def train(max_steps: int = 600, wiki_per_level: int = 1500, out_dir: Path | None = None, model_name: str = BASE_MODEL):
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments

    out_dir = out_dir or ROOT / "results" / "lora_adapter"
    tok = AutoTokenizer.from_pretrained(model_name)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    data = build_training_set(wiki_per_level)
    encoded = [encode(tok, ex) for ex in data]
    print(f"Training examples: {len(encoded)} "
          f"(OSE {sum(d['dataset'] == 'onestopenglish' for d in data)}, "
          f"WikiLarge {sum(d['dataset'] == 'wikilarge' for d in data)})")

    model = AutoModelForCausalLM.from_pretrained(model_name, dtype=torch.float16, device_map={"": 0})
    model.config.use_cache = False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    for p in model.parameters():           # T4 has no bf16: keep base in fp16, train LoRA weights in fp32
        if p.requires_grad:
            p.data = p.data.float()
    model.print_trainable_parameters()

    args = TrainingArguments(
        output_dir=str(out_dir / "checkpoints"), max_steps=max_steps,
        per_device_train_batch_size=8, gradient_accumulation_steps=2,
        learning_rate=2e-4, lr_scheduler_type="cosine", warmup_steps=max(1, int(0.03 * max_steps)),
        logging_steps=25, save_strategy="no", fp16=True, report_to="none",
        remove_unused_columns=False, seed=42)
    trainer = Trainer(model=model, args=args, train_dataset=encoded, data_collator=Collator(tok.pad_token_id))
    trainer.train()
    model.save_pretrained(out_dir)
    tok.save_pretrained(out_dir)
    (out_dir / "training_log.json").write_text(json.dumps(trainer.state.log_history, indent=1))
    meta = {"base_model": model_name, "lora_r": 16, "lora_alpha": 32, "max_steps": max_steps,
            "effective_batch": 16, "lr": 2e-4, "train_examples": len(encoded)}
    (out_dir / "training_meta.json").write_text(json.dumps(meta, indent=1))
    model.config.use_cache = True
    return model, tok, meta


# ------------------------------------------------------------------------- generate
def generate(model, tok, rows: list[dict], batch_size: int = 16, max_new_tokens: int = 160) -> list[str]:
    import torch
    tok.padding_side = "left"
    model.eval()
    outs = []
    for i in range(0, len(rows), batch_size):
        chunk = rows[i:i + batch_size]
        prompts = [tok.apply_chat_template(messages(r["source"], r["target_level"]), tokenize=False,
                                           add_generation_prompt=True) for r in chunk]
        enc = tok(prompts, return_tensors="pt", padding=True, add_special_tokens=False).to(model.device)
        with torch.no_grad():
            gen = model.generate(**enc, max_new_tokens=max_new_tokens, do_sample=False,
                                 pad_token_id=tok.pad_token_id)
        for g in gen[:, enc["input_ids"].shape[1]:]:
            outs.append(tok.decode(g, skip_special_tokens=True).strip())
        print(f"  generated {min(i + batch_size, len(rows))}/{len(rows)}")
    return outs
