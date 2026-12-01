"""Run the B2 lexical baseline on the evaluation sample (needs a GPU or ~10 min CPU).

    python scripts/run_lexical.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.baselines.lexical import LexicalSimplifier  # noqa: E402
from src.io_utils import load_test, write_outputs  # noqa: E402

if __name__ == "__main__":
    import torch
    ls = LexicalSimplifier(device=0 if torch.cuda.is_available() else -1)
    for ds in ("onestopenglish", "asset"):
        rows = load_test(ds)
        outs, n_changes = [], 0
        for r in rows:
            out, changes = ls.simplify(r["source"])
            outs.append(out)
            n_changes += len(changes)
        print(f"B2 {ds}: {len(rows)} sentences, {n_changes} words replaced -> "
              f"{write_outputs('B2', ds, rows, outs, {'model': 'bert-base-uncased'}).relative_to(ROOT)}")
        for r, o in list(zip(rows, outs))[:3]:
            print("   SRC:", r["source"], "\n   OUT:", o)
