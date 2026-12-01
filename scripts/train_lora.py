"""Train the S4 LoRA model and generate its outputs on the evaluation sample (GPU needed).

    python scripts/train_lora.py                 # ~30-40 min on a free Colab T4
    python scripts/train_lora.py --max-steps 50  # quick smoke test (~3 min)
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.io_utils import load_test, write_outputs  # noqa: E402
from src.train import lora  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-steps", type=int, default=600)
    ap.add_argument("--wiki-per-level", type=int, default=1500)
    args = ap.parse_args()

    model, tok, meta = lora.train(max_steps=args.max_steps, wiki_per_level=args.wiki_per_level)
    for ds in ("onestopenglish", "asset"):
        rows = load_test(ds)
        outs = lora.generate(model, tok, rows)
        path = write_outputs("S4", ds, rows, outs, {"model": f"{meta['base_model']}+LoRA", **meta})
        print(f"S4 {ds}: {len(rows)} outputs -> {path.relative_to(ROOT)}")
        for r, o in list(zip(rows, outs))[:3]:
            print("   SRC:", r["source"], f"\n   OUT ({r['target_level']}):", o)
