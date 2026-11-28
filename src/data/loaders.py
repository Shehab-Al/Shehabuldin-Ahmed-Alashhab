"""Loaders for ASSET, WikiLarge and OneStopEnglish.

Every loader returns a list of dicts so the rest of the pipeline can treat
all corpora the same way:

    {"id": str, "source": str, "target": str | list[str], "level": str | None,
     "dataset": str, "split": str}
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"

# OneStopEnglish reading levels mapped to CEFR targets (proposal, Section 3.2).
OSE_TO_CEFR = {"ele": "A2", "int": "B1", "adv": "B2"}


# --------------------------------------------------------------------------- ASSET
def load_asset(split: str = "test") -> list[dict]:
    """split = 'valid' (2,000 sentences) or 'test' (359). Each has 10 references."""
    d = RAW / "asset" / "dataset"
    src = _lines(d / f"asset.{split}.orig")
    refs = [_lines(d / f"asset.{split}.simp.{i}") for i in range(10)]
    return [
        {"id": f"asset-{split}-{i}", "source": s, "target": [r[i] for r in refs],
         "level": None, "dataset": "asset", "split": split}
        for i, s in enumerate(src)
    ]


# ----------------------------------------------------------------------- WikiLarge
_PTB = {"-LRB-": "(", "-RRB-": ")", "-LSB-": "[", "-RSB-": "]",
        "-LCB-": "{", "-RCB-": "}", "``": '"', "''": '"'}


def detokenize(text: str) -> str:
    """WikiLarge is PTB-tokenised ('word , word -LRB- x -RRB-'). Undo the common cases."""
    for k, v in _PTB.items():
        text = text.replace(k, v)
    text = re.sub(r"\s+([.,;:!?%)\]}])", r"\1", text)
    text = re.sub(r"([(\[{$])\s+", r"\1", text)
    text = re.sub(r"\s+(n't|'s|'re|'ve|'ll|'d|'m)\b", r"\1", text)
    text = re.sub(r'"\s*([^"]*?)\s*"', r'"\1"', text)  # '" The Drill "' -> '"The Drill"'
    return re.sub(r"\s{2,}", " ", text).strip()


def load_wikilarge(split: str = "train", detok: bool = True) -> list[dict]:
    """split = 'train' (296,402 pairs), 'valid' (992) or 'test' (359).

    Uses the *.ori.* files (original entities, not anonymised NE tags).
    """
    d = RAW / "wikilarge" / "data-simplification" / "wikilarge"
    src = _lines(d / f"wiki.full.aner.ori.{split}.src")
    dst = _lines(d / f"wiki.full.aner.ori.{split}.dst")
    assert len(src) == len(dst), "WikiLarge source/target length mismatch"
    f = detokenize if detok else (lambda x: x)
    return [
        {"id": f"wikilarge-{split}-{i}", "source": f(s), "target": f(t),
         "level": None, "dataset": "wikilarge", "split": split}
        for i, (s, t) in enumerate(zip(src, dst))
    ]


# ------------------------------------------------------------------ OneStopEnglish
def load_onestopenglish_texts() -> list[dict]:
    """189 articles x 3 levels. Returns one row per article with all three versions."""
    d = RAW / "onestopenglish" / "Texts-SeparatedByReadingLevel"
    rows = []
    for adv in sorted((d / "Adv-Txt").glob("*-adv.txt")):
        name = adv.name[: -len("-adv.txt")]
        versions = {}
        for lvl, folder in (("adv", "Adv-Txt"), ("int", "Int-Txt"), ("ele", "Ele-Txt")):
            p = d / folder / f"{name}-{lvl}.txt"
            if p.exists():
                versions[OSE_TO_CEFR[lvl]] = _clean(p.read_text(encoding="utf-8-sig"))
        rows.append({"id": f"ose-{name}", "versions": versions, "dataset": "onestopenglish"})
    return rows


def load_onestopenglish_pairs() -> list[dict]:
    """Sentence-aligned pairs (5,994 total). The harder level is always 'source'.

    In each file the two sentences appear in the order of the file name,
    e.g. ELE-INT.txt lists the Elementary sentence first.
    """
    d = RAW / "onestopenglish" / "Sentence-Aligned"
    rank = {"ADV": 3, "INT": 2, "ELE": 1}
    rows = []
    for fname in ("ADV-ELE.txt", "ADV-INT.txt", "ELE-INT.txt"):
        first, second = fname[:-4].split("-")
        text = (d / fname).read_text(encoding="utf-8-sig")
        for i, block in enumerate(b for b in text.split("*******") if b.strip()):
            a, b = [s.strip() for s in block.strip().split("\n")[:2]]
            (hard, hl), (easy, el) = sorted([(a, first), (b, second)], key=lambda x: -rank[x[1]])
            rows.append({
                "id": f"ose-{fname[:-4].lower()}-{i}", "source": hard, "target": easy,
                "source_level": OSE_TO_CEFR[hl.lower()], "level": OSE_TO_CEFR[el.lower()],
                "dataset": "onestopenglish", "split": "all",
            })
    return rows


# ------------------------------------------------------------------------- helpers
def _lines(path: Path) -> list[str]:
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run: python scripts/download_data.py")
    return path.read_text(encoding="utf-8").rstrip("\n").split("\n")


def _clean(text: str) -> str:
    lines = [l.strip() for l in text.splitlines()]
    lines = [l for l in lines if l and l.lower() not in {"intermediate", "elementary", "advanced"}]
    return "\n".join(lines)
