"""Run one system over a test set and save its outputs (proposal Section 3.4).

Examples
    py scripts/run_simplify.py --system S2 --dataset onestopenglish --dry-run   # show prompt, no API call
    py scripts/run_simplify.py --system S2 --dataset onestopenglish --limit 20  # small trial
    py scripts/run_simplify.py --system S2 --dataset asset                      # full ASSET test
    py scripts/run_simplify.py --system B1 --dataset asset                      # identity baseline

Systems: B1 (identity), S1 (generic prompt), S2 (CEFR zero-shot), S3 (CEFR few-shot).
Target level: OneStopEnglish rows use their gold level (A2/B1); ASSET has none,
so --asset-level is used (default B1, the middle of the study's B1-B2 readers).

Outputs go to results/outputs/<system>/<split>_<dataset>.jsonl. Already finished ids
are skipped, so if the free daily quota runs out just run the same command again later.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.pipeline import stages  # noqa: E402

SYSTEMS = ["B1", "S1", "S2", "S3"]


def load_rows(split: str, dataset: str) -> list[dict]:
    path = ROOT / "data" / "processed" / f"{split}.jsonl"
    if not path.exists():
        sys.exit(f"{path} missing - run: py scripts/prepare_data.py")
    return [r for r in map(json.loads, path.open(encoding="utf-8")) if r["dataset"] == dataset]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", required=True, choices=SYSTEMS)
    ap.add_argument("--dataset", required=True, choices=["asset", "onestopenglish"])
    ap.add_argument("--split", default="test", choices=["dev", "test"])
    ap.add_argument("--asset-level", default="B1", choices=list(stages.CEFR_TARGETS))
    ap.add_argument("--limit", type=int, help="only the first N rows (for trials)")
    ap.add_argument("--sample", action="store_true",
                    help="only the evaluation sample in data/test_sample_ids.json (100 OSE + 80 ASSET)")
    ap.add_argument("--delay", type=float, default=4.0, help="seconds between requests (free tier ~15/min)")
    ap.add_argument("--dry-run", action="store_true", help="print the first prompt and exit")
    args = ap.parse_args()

    rows = load_rows(args.split, args.dataset)
    if args.sample:
        keep = set(json.loads((ROOT / "data" / "test_sample_ids.json").read_text(encoding="utf-8"))[args.dataset])
        rows = [r for r in rows if r["id"] in keep]
    rows = rows[: args.limit]
    for r in rows:
        r["target_level"] = r["level"] or args.asset_level

    if args.dry_run:
        r = rows[0]
        print(f"{len(rows)} rows. First prompt ({args.system}, level {r['target_level']}):\n" + "-" * 60)
        print(r["source"] if args.system == "B1" else stages.build_prompt(r["source"], r["target_level"], args.system))
        return

    out_dir = ROOT / "results" / "outputs" / args.system
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{args.split}_{args.dataset}.jsonl"
    done = {json.loads(l)["id"] for l in out_path.open(encoding="utf-8")} if out_path.exists() else set()
    todo = [r for r in rows if r["id"] not in done]
    print(f"{args.system} on {args.split}/{args.dataset}: {len(done)} done, {len(todo)} to go -> {out_path.relative_to(ROOT)}")

    llm = meta = None
    if args.system != "B1":
        from src.llm import DailyQuotaExceeded, Gemini
        llm = Gemini()
        meta = llm.meta()
        print(f"model={meta['model']} temperature={meta['temperature']} thinking={meta['thinking']} "
              f"date={meta['access_date']}")

    with out_path.open("a", encoding="utf-8") as f:
        for i, r in enumerate(todo, 1):
            t0 = time.time()
            if args.system == "B1":
                output = r["source"]
            else:
                try:
                    output = stages.simplify(r["source"], r["target_level"], args.system, llm)
                except DailyQuotaExceeded:
                    print(f"\nDaily free quota reached after {i - 1} new rows. Progress saved - "
                          "run the same command tomorrow to continue.")
                    return
                meta = llm.meta()  # thinking level may have been adjusted on the first call
                time.sleep(args.delay)
            f.write(json.dumps({"id": r["id"], "system": args.system, "dataset": args.dataset,
                                "target_level": r["target_level"], "source": r["source"],
                                "output": output, **(meta or {})}, ensure_ascii=False) + "\n")
            f.flush()
            if args.system != "B1" or i % 50 == 0 or i == len(todo):
                print(f"  {len(done) + i}/{len(rows)}  ({time.time() - t0:.1f}s)")
    print("Finished.")


if __name__ == "__main__":
    main()
