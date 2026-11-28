"""Cleaning and filtering rules (proposal Section 3.2, 'Preparation').

Every rule returns a reason string when a pair is rejected, so the report can
show how many pairs each rule removed.
"""
import re
from difflib import SequenceMatcher

MOJIBAKE = re.compile(r"[âÃÂ€�]")
WORD = re.compile(r"[A-Za-z0-9']+")

# Thresholds - documented in results/data_preparation.md
MIN_WORDS, MAX_WORDS = 5, 80          # source length
MIN_TARGET_WORDS = 3
MAX_LENGTH_RATIO = 1.2                # target may not be much longer than source
MIN_SIM, MAX_SIM = 0.30, 0.95         # word-level similarity: <0.30 misaligned, >0.95 no real change


def n_words(s: str) -> int:
    return len(s.split())


def similarity(a: str, b: str) -> float:
    """Word-level similarity in [0, 1] (1 = identical). Proxy for normalised edit distance."""
    return SequenceMatcher(None, a.lower().split(), b.lower().split(), autojunk=False).ratio()


def reject_reason(source: str, target: str) -> str | None:
    if MOJIBAKE.search(source) or MOJIBAKE.search(target):
        return "encoding_errors"
    ns, nt = n_words(source), n_words(target)
    if ns < MIN_WORDS:
        return "source_too_short"
    if ns > MAX_WORDS:
        return "source_too_long"
    if nt < MIN_TARGET_WORDS:
        return "target_too_short"
    if source.strip().lower() == target.strip().lower():
        return "identical"
    if nt > MAX_LENGTH_RATIO * ns:
        return "target_longer"
    sim = similarity(source, target)
    if sim > MAX_SIM:
        return "near_identical"
    if sim < MIN_SIM:
        return "misaligned"
    return None


def norm_key(s: str) -> str:
    return " ".join(WORD.findall(s.lower()))
