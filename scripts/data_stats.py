"""Print descriptive statistics for every corpus (useful for the report's Data section).

    python scripts/data_stats.py
"""
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.data import loaders as L  # noqa: E402

try:
    import textstat
    textstat.flesch_kincaid_grade("This is a test.")  # needs NLTK 'cmudict'
except Exception:  # FKGL is optional here
    print("(FKGL skipped: run  pip install textstat  and  python -m nltk.downloader cmudict)\n")
    textstat = None


def words(s: str) -> int:
    return len(s.split())


def describe(name: str, srcs: list[str], tgts: list[str]) -> None:
    sw, tw = [words(s) for s in srcs], [words(t) for t in tgts]
    line = (f"{name:<28} n={len(srcs):>7,}  src words={st.mean(sw):5.1f}  "
            f"tgt words={st.mean(tw):5.1f}  compression={st.mean(tw)/st.mean(sw):.2f}  "
            f"identical={sum(s == t for s, t in zip(srcs, tgts))/len(srcs):6.1%}")
    if textstat:
        sample = slice(0, 2000)
        fs = st.mean(textstat.flesch_kincaid_grade(s) for s in srcs[sample])
        ft = st.mean(textstat.flesch_kincaid_grade(t) for t in tgts[sample])
        line += f"  FKGL {fs:4.1f} -> {ft:4.1f}"
    print(line)


if __name__ == "__main__":
    print("== ASSET (first reference shown as target)")
    for split in ("valid", "test"):
        rows = L.load_asset(split)
        describe(f"asset/{split}", [r["source"] for r in rows], [r["target"][0] for r in rows])

    print("\n== WikiLarge")
    for split in ("train", "valid", "test"):
        rows = L.load_wikilarge(split)
        describe(f"wikilarge/{split}", [r["source"] for r in rows], [r["target"] for r in rows])

    print("\n== OneStopEnglish")
    texts = L.load_onestopenglish_texts()
    print(f"articles={len(texts)}  texts={sum(len(t['versions']) for t in texts)}")
    for lvl in ("B2", "B1", "A2"):
        w = [words(t["versions"][lvl]) for t in texts if lvl in t["versions"]]
        print(f"  {lvl}: mean words per article = {st.mean(w):.0f}")
    pairs = L.load_onestopenglish_pairs()
    for a, b in (("B2", "A2"), ("B2", "B1"), ("B1", "A2")):
        sub = [p for p in pairs if p["source_level"] == a and p["level"] == b]
        describe(f"ose pairs {a}->{b}", [p["source"] for p in sub], [p["target"] for p in sub])
