"""Phase 2b - clean, filter, CEFR-label and split the data (proposal Section 3.2).

    py scripts/prepare_data.py

Outputs
  data/processed/train.jsonl   WikiLarge (filtered, labelled) + OneStopEnglish train articles
  data/processed/dev.jsonl     OneStopEnglish dev articles + ASSET valid
  data/processed/test.jsonl    OneStopEnglish test articles + ASSET test
  data/processed/cefr_classifier.joblib
  results/data_preparation.md  every number needed for the report's Data section
  results/manual_cefr_check.csv 100 WikiLarge targets to label by hand (validates the classifier)
"""
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold, cross_val_predict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data import cefr, clean  # noqa: E402
from src.data import loaders as L  # noqa: E402

SEED = 42
OUT = ROOT / "data" / "processed"
RES = ROOT / "results"
SPLIT = {"train": 0.70, "dev": 0.15, "test": 0.15}  # OneStopEnglish, by article
report: list[str] = []


def log(line: str = "") -> None:
    print(line)
    report.append(line)


def split_sentences(text: str) -> list[str]:
    parts = re.split(r'(?<=[.!?])\s+(?=[A-Z"“‘])', text.replace("\n", " "))
    return [p.strip() for p in parts if len(p.split()) >= 4]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


# ----------------------------------------------------------------------------- 1
def split_ose_articles():
    texts = L.load_onestopenglish_texts()
    ids = sorted(t["id"] for t in texts)
    random.Random(SEED).shuffle(ids)
    n_tr = round(len(ids) * SPLIT["train"]); n_dev = round(len(ids) * SPLIT["dev"])
    which = {a: "train" for a in ids[:n_tr]}
    which.update({a: "dev" for a in ids[n_tr:n_tr + n_dev]})
    which.update({a: "test" for a in ids[n_tr + n_dev:]})
    return texts, which


def assign_pairs_to_articles(texts, pairs):
    """Sentence-aligned files carry no article id: match each pair to the article
    whose text (at the source level) shares the most words with it."""
    tok = lambda s: set(re.findall(r"[a-z0-9']+", s.lower()))
    index = {lvl: [(t["id"], tok(t["versions"].get(lvl, ""))) for t in texts] for lvl in cefr.LEVELS}
    kept, dropped = [], 0
    for p in pairs:
        words = tok(p["source"]) | tok(p["target"])
        score, art = max((len(words & tx) / len(words), a) for a, tx in index[p["source_level"]])
        if score < 0.8:
            dropped += 1
            continue
        kept.append({**p, "article": art})
    return kept, dropped


# ----------------------------------------------------------------------------- 2
def train_cefr_classifier(texts, which):
    X, y, groups = [], [], []
    for t in texts:
        if which[t["id"]] != "train":   # classifier never sees dev/test articles
            continue
        for lvl, txt in t["versions"].items():
            for s in split_sentences(txt):
                X.append(s); y.append(lvl); groups.append(t["id"])
    F, y = cefr.featurize(X), np.array(y)

    pred = cross_val_predict(cefr.build_model(), F, y, groups=groups, cv=GroupKFold(5))
    lv = {l: i for i, l in enumerate(cefr.LEVELS)}
    within1 = np.mean([abs(lv[a] - lv[b]) <= 1 for a, b in zip(pred, y)])
    log("## 2. CEFR classifier (sentence level, trained on OneStopEnglish train articles)")
    log(f"- Training sentences: {len(X):,} " + str({str(k): v for k, v in Counter(y.tolist()).items()}))
    log(f"- 5-fold article-grouped CV: accuracy = {accuracy_score(y, pred):.3f}, "
        f"macro-F1 = {f1_score(y, pred, average='macro'):.3f}, within one level = {within1:.3f} "
        f"(chance = 0.333)")
    cm = confusion_matrix(y, pred, labels=cefr.LEVELS)
    log("- Confusion matrix (rows = true A2/B1/B2, cols = predicted):")
    for lvl, row in zip(cefr.LEVELS, cm):
        log(f"    {lvl}: {list(map(int, row))}")
    model = cefr.build_model().fit(F, y)
    return model


def difficulty(model, sentences):
    """Continuous difficulty in [0, 2]: expected level index (A2=0, B1=1, B2=2)."""
    proba = model.predict_proba(cefr.featurize(sentences))
    order = [list(model.classes_).index(l) for l in cefr.LEVELS]
    return proba[:, order] @ np.array([0.0, 1.0, 2.0])


# ----------------------------------------------------------------------------- 3
def prepare_wikilarge(model, asset_keys):
    rows = L.load_wikilarge("train")
    log("## 3. WikiLarge filtering")
    log(f"- Raw training pairs: {len(rows):,}")
    reasons, kept, seen = Counter(), [], set()
    for r in rows:
        key = clean.norm_key(r["source"])
        if key in asset_keys:
            reasons["overlaps_asset (leakage)"] += 1; continue
        if key in seen:
            reasons["duplicate_source"] += 1; continue
        why = clean.reject_reason(r["source"], r["target"])
        if why:
            reasons[why] += 1; continue
        seen.add(key)
        kept.append(r)
    for why, n in reasons.most_common():
        log(f"    - removed {why}: {n:,}")
    log(f"- Kept: {len(kept):,} ({len(kept)/len(rows):.1%})")

    # CEFR label for each target. Hard argmax is weak at sentence level (see section 2),
    # so labels come from the continuous difficulty score, cut at OneStopEnglish-calibrated
    # thresholds (midpoints between the mean scores of A2, B1 and B2 sentences).
    tgt = difficulty(model, [r["target"] for r in kept])
    src = difficulty(model, [r["source"] for r in kept])
    return kept, src, tgt


def calibrate_cuts(model, texts, which):
    means = {}
    for lvl in cefr.LEVELS:
        sents = [s for t in texts if which[t["id"]] == "dev"
                 for s in split_sentences(t["versions"].get(lvl, ""))]
        means[lvl] = float(np.mean(difficulty(model, sents)))
    cuts = ((means["A2"] + means["B1"]) / 2, (means["B1"] + means["B2"]) / 2)
    return means, cuts


def to_level(score, cuts):
    return "A2" if score < cuts[0] else "B1" if score < cuts[1] else "B2"


# ----------------------------------------------------------------------------- main
def main():
    OUT.mkdir(parents=True, exist_ok=True); RES.mkdir(exist_ok=True)
    log("# Data preparation report (generated by scripts/prepare_data.py)")
    log(f"Random seed: {SEED}\n")

    texts, which = split_ose_articles()
    log("## 1. OneStopEnglish article split (no article appears in more than one split)")
    log(f"- Articles: {len(texts)} -> " + ", ".join(f"{s} {sum(v == s for v in which.values())}" for s in SPLIT))
    pairs, dropped = assign_pairs_to_articles(texts, L.load_onestopenglish_pairs())
    log(f"- Sentence-aligned pairs: {len(pairs) + dropped:,}; matched to an article: {len(pairs):,}; "
        f"unmatched (dropped): {dropped}\n")

    model = train_cefr_classifier(texts, which)
    means, cuts = calibrate_cuts(model, texts, which)
    log(f"- Mean difficulty score on dev articles (A2=0 ... B2=2): "
        + ", ".join(f"{k} {v:.3f}" for k, v in means.items()))
    log(f"- Label cut points: A2 < {cuts[0]:.3f} <= B1 < {cuts[1]:.3f} <= B2")
    dev_pairs = [p for p in pairs if which[p["article"]] == "dev"]
    s, t = difficulty(model, [p["source"] for p in dev_pairs]), difficulty(model, [p["target"] for p in dev_pairs])
    log(f"- Pair ranking on dev pairs (harder version scored higher): {np.mean(s > t):.3f} "
        f"(n={len(dev_pairs):,}; chance = 0.5)\n")
    joblib.dump(model, OUT / "cefr_classifier.joblib")

    asset = {"dev": L.load_asset("valid"), "test": L.load_asset("test")}
    asset_keys = {clean.norm_key(r["source"]) for rows in asset.values() for r in rows}
    wl, wl_src, wl_tgt = prepare_wikilarge(model, asset_keys)
    simpler = wl_tgt < wl_src
    log(f"- Target scored easier than source: {simpler.mean():.1%}")

    train = []
    for r, s_score, t_score in zip(wl, wl_src, wl_tgt):
        train.append({"id": r["id"], "dataset": "wikilarge", "source": r["source"], "target": r["target"],
                      "level": to_level(t_score, cuts), "level_source": "classifier",
                      "difficulty_source": round(float(s_score), 3),
                      "difficulty_target": round(float(t_score), 3)})
    log("- WikiLarge target labels: " + str(dict(Counter(r["level"] for r in train))) + "\n")

    out = {"train": train, "dev": [], "test": []}
    for p in pairs:
        if clean.reject_reason(p["source"], p["target"]) in {"identical", "encoding_errors"}:
            continue
        out[which[p["article"]]].append({
            "id": p["id"], "dataset": "onestopenglish", "article": p["article"],
            "source": p["source"], "target": p["target"], "source_cefr": p["source_level"],
            "level": p["level"], "level_source": "gold"})
    for split, rows in asset.items():
        for r in rows:
            out[split].append({"id": r["id"], "dataset": "asset", "source": r["source"],
                               "target": r["target"], "level": None, "level_source": None})

    log("## 4. Final splits")
    log("| split | total | wikilarge | onestopenglish | asset |")
    log("|---|---|---|---|---|")
    for split, rows in out.items():
        c = Counter(r["dataset"] for r in rows)
        log(f"| {split} | {len(rows):,} | {c['wikilarge']:,} | {c['onestopenglish']:,} | {c['asset']:,} |")
        write_jsonl(OUT / f"{split}.jsonl", rows)
    ose_lvls = {s: dict(Counter(r["level"] for r in rows if r["dataset"] == "onestopenglish")) for s, rows in out.items()}
    log(f"\nOneStopEnglish target levels per split: {ose_lvls}")
    log("\nNotes")
    log("- ASSET has no CEFR labels; it is used for tuning (dev) and reference-based evaluation (test) only.")
    log("- WikiLarge CEFR labels are automatic and noisy; validate with results/manual_cefr_check.csv.")
    log("- The classifier is used for labelling only. RQ1 CEFR-level evaluation should use an independent "
        "measure (e.g. a CEFR word list or expert rating) to avoid circularity.")

    rnd = random.Random(SEED)
    sample = rnd.sample(train, 100)
    with (RES / "manual_cefr_check.csv").open("w", encoding="utf-8-sig") as f:
        f.write("id,target,predicted_level,your_level(A2/B1/B2)\n")
        for r in sample:
            f.write(f'{r["id"]},"{r["target"].replace(chr(34), chr(39))}",{r["level"]},\n')

    (RES / "data_preparation.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"\nWrote {OUT.relative_to(ROOT)}/ and results/data_preparation.md")


if __name__ == "__main__":
    main()
