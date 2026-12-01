"""Automatic evaluation of all systems (proposal Section 3.5, RQ1).

    py scripts/evaluate.py

Reads results/outputs/<system>/test_<dataset>.jsonl and compares systems on the
sentences that EVERY system has finished (so the comparison is always paired).
Writes results/evaluation.md (tables for the report) and results/evaluation.csv.

Metrics
  SARI (+ keep/del/add)  simplification quality vs references (ASSET: 10 refs, OSE: 1)
  FKGL                   readability of the outputs (lower = easier)
  Hard-word %            share of words rarer than Zipf 4.0 (wordfreq) - an independent
                         vocabulary-difficulty measure, not the CEFR classifier
  Words/sent, compression, split %, unchanged %
  Level sensitivity (OSE) how much each system lowers the difficulty score, for A2 vs
                         B1 targets. A CEFR-aware system should lower it more for A2.
                         (Uses the Phase 2 classifier - indicative only.)
  Wilcoxon p             paired test of sentence-level SARI against S1 (generic prompt)
"""
import csv
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.eval.sari import sentence_sari  # noqa: E402

OUT = ROOT / "results" / "outputs"
ORDER = ["B1", "B2", "S1", "S2", "S3", "S4", "S5"]
NAMES = {"B1": "Identity", "B2": "Lexical baseline", "S1": "Generic prompt", "S2": "CEFR zero-shot",
         "S3": "CEFR few-shot", "S4": "LoRA", "S5": "+ verification"}
_WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")


def load_refs(dataset):
    rows = [json.loads(l) for l in (ROOT / "data" / "processed" / "test.jsonl").open(encoding="utf-8")]
    out = {}
    for r in rows:
        if r["dataset"] == dataset:
            out[r["id"]] = {"refs": r["target"] if isinstance(r["target"], list) else [r["target"]],
                            "level": r["level"]}
    return out


def load_outputs(dataset):
    systems = {}
    for d in sorted(OUT.iterdir()) if OUT.exists() else []:
        f = d / f"test_{dataset}.jsonl"
        if f.exists():
            rows = {}
            for line in f.open(encoding="utf-8"):
                r = json.loads(line)
                rows[r["id"]] = r
            if rows:
                systems[d.name] = rows
    return systems


def n_sentences(text):
    return max(1, len(re.findall(r"[.!?](\s|$)", text.strip())))


def hard_word_rate(texts):
    from wordfreq import zipf_frequency
    words = [w for t in texts for w in _WORD.findall(t) if not w[0].isupper()]
    return 100 * sum(zipf_frequency(w.lower(), "en") < 4.0 for w in words) / max(1, len(words))


def fkgl(texts):
    try:
        import textstat
        return textstat.flesch_kincaid_grade(" ".join(texts))
    except Exception:
        return float("nan")


def difficulty(texts):
    try:
        import joblib
        from src.data import cefr
        model = joblib.load(ROOT / "data" / "processed" / "cefr_classifier.joblib")
        proba = model.predict_proba(cefr.featurize(texts))
        idx = [list(model.classes_).index(l) for l in cefr.LEVELS]
        return [p[idx[1]] * 1 + p[idx[2]] * 2 for p in proba]
    except Exception:
        return None


def evaluate(dataset, lines, csv_rows):
    refs = load_refs(dataset)
    systems = load_outputs(dataset)
    if not systems:
        return
    common = set.intersection(*(set(v) for v in systems.values())) & set(refs)
    ids = sorted(common)
    names = sorted(systems, key=lambda s: ORDER.index(s) if s in ORDER else 99)
    lines.append(f"\n## {dataset} (n = {len(ids)} sentences finished by all systems: {', '.join(names)})\n")
    if not ids:
        lines.append("No sentences in common yet.")
        return
    models = {s: next(iter(systems[s].values())).get("model", "-") for s in names}

    per_sent = {}
    head = "| System | SARI | keep | del | add | FKGL | Hard-word % | Words/sent | Compression | Split % | Unchanged % |"
    lines += [head, "|---" * (head.count("|") - 1) + "|"]
    for s in names:
        rows = [systems[s][i] for i in ids]
        src = [r["source"] for r in rows]
        out = [r["output"] for r in rows]
        sc = [sentence_sari(a, b, refs[i]["refs"]) for a, b, i in zip(src, out, ids)]
        per_sent[s] = [x["sari"] for x in sc]
        m = {k: st.mean(x[k] for x in sc) for k in ("sari", "keep", "del", "add")}
        words = [len(o.split()) for o in out]
        sents = [n_sentences(o) for o in out]
        row = {
            "dataset": dataset, "system": s, "name": NAMES.get(s, s), "model": models[s], "n": len(ids),
            "SARI": m["sari"], "keep": m["keep"], "del": m["del"], "add": m["add"],
            "FKGL": fkgl(out), "hard_word_pct": hard_word_rate(out),
            "words_per_sent": sum(words) / sum(sents),
            "compression": st.mean(len(o.split()) / max(1, len(a.split())) for a, o in zip(src, out)),
            "split_pct": 100 * st.mean(n > 1 for n in sents),
            "unchanged_pct": 100 * st.mean(a.strip() == o.strip() for a, o in zip(src, out)),
        }
        csv_rows.append(row)
        lines.append(f"| {s} {row['name']} | {row['SARI']:.2f} | {row['keep']:.1f} | {row['del']:.1f} | "
                     f"{row['add']:.1f} | {row['FKGL']:.2f} | {row['hard_word_pct']:.1f} | "
                     f"{row['words_per_sent']:.1f} | {row['compression']:.2f} | {row['split_pct']:.0f} | "
                     f"{row['unchanged_pct']:.0f} |")

    if "S1" in per_sent:
        from scipy.stats import wilcoxon
        lines.append("\nPaired Wilcoxon signed-rank test on sentence-level SARI vs S1 (generic prompt):\n")
        for s in names:
            if s == "S1":
                continue
            diff = [a - b for a, b in zip(per_sent[s], per_sent["S1"])]
            p = wilcoxon(per_sent[s], per_sent["S1"]).pvalue if any(diff) else 1.0
            lines.append(f"- {s} vs S1: mean difference {st.mean(diff):+.2f} SARI, p = {p:.4f}"
                         f"{' (significant at 0.05)' if p < 0.05 else ''}")

    if dataset == "onestopenglish":
        lines.append("\nCEFR level sensitivity - mean difficulty REDUCTION from source to output "
                     "(difficulty score: A2=0, B1=1, B2=2; Phase 2 classifier, indicative only).\n"
                     "A level-aware system should reduce difficulty MORE for A2 targets than for B1 targets:\n")
        lines.append("| System | Reduction, A2 targets | Reduction, B1 targets | A2 minus B1 |")
        lines.append("|---|---|---|---|")
        for s in names:
            rows = [systems[s][i] for i in ids]
            d_out = difficulty([r["output"] for r in rows])
            d_src = difficulty([r["source"] for r in rows])
            if d_out is None:
                lines.append("(classifier not available - run scripts/prepare_data.py)")
                break
            red = [a - b for a, b in zip(d_src, d_out)]
            a2 = [x for x, i in zip(red, ids) if refs[i]["level"] == "A2"]
            b1 = [x for x, i in zip(red, ids) if refs[i]["level"] == "B1"]
            if a2 and b1:
                lines.append(f"| {s} | {st.mean(a2):+.3f} | {st.mean(b1):+.3f} | {st.mean(a2) - st.mean(b1):+.3f} |")

    lines.append("\nModels: " + "; ".join(f"{s} = {m}" for s, m in models.items()))


def main():
    lines = ["# Automatic evaluation (generated by scripts/evaluate.py)",
             "SARI: Xu et al. (2016), EASSE convention. FKGL: textstat. Hard words: wordfreq Zipf < 4.0."]
    csv_rows = []
    for dataset in ("asset", "onestopenglish"):
        evaluate(dataset, lines, csv_rows)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "evaluation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if csv_rows:
        with (ROOT / "results" / "evaluation.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(csv_rows[0]))
            w.writeheader()
            w.writerows(csv_rows)
    print("\n".join(lines))
    print("\nSaved results/evaluation.md and results/evaluation.csv")


if __name__ == "__main__":
    main()
