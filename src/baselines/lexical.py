"""B2 - lexical simplification baseline (proposal Section 3.4).

Classic LS pipeline (Paetzold & Specia 2017; North et al. 2025):
  1. identify complex words  - lower-case alphabetic words rarer than Zipf 4.0
  2. generate substitutes    - masked language model (BERT) predictions for the masked word
  3. filter                  - drop the word itself, inflections of it, non-words, stopwords,
                               and candidates whose ending (-ing/-ed/-ly/-s) does not match
  4. rank                    - keep candidates more frequent than the original; pick the best
                               combination of MLM probability and word frequency
Only words are replaced; sentence structure is never changed.
"""
import re

from wordfreq import zipf_frequency

COMPLEX_ZIPF = 4.0     # words rarer than this are candidates for replacement
MIN_GAIN = 0.25        # substitute must be at least this much more frequent (Zipf points)
TOP_K = 30
STOP = {"the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "at", "for", "with", "is", "are",
        "was", "were", "be", "been", "it", "this", "that", "he", "she", "they", "we", "you", "i", "not",
        "because", "which", "who", "when", "where", "there", "their", "his", "her", "its", "from", "by",
        "as", "so", "if", "than", "then", "also", "very", "more", "most", "some", "any", "all", "such"}
_WORD = re.compile(r"[A-Za-z]+")


def is_complex(word: str) -> bool:
    return (word.isalpha() and word.islower() and len(word) > 3
            and zipf_frequency(word, "en") < COMPLEX_ZIPF)


def _same_stem(a: str, b: str) -> bool:
    a, b = a.lower(), b.lower()
    n = min(len(a), len(b), 5)
    return a[:n] == b[:n]


_SUFFIXES = ("ing", "ed", "ly", "s")


def same_form(original: str, cand: str) -> bool:
    """Cheap part-of-speech/inflection agreement: -ing/-ed/-ly/-s must match."""
    for suf in _SUFFIXES:
        if original.endswith(suf) != cand.endswith(suf):
            if suf == "s" and (original.endswith("ss") or cand.endswith("ss")):
                continue
            return False
    return True


def choose_substitute(original: str, candidates: list[tuple[str, float]]) -> str | None:
    """candidates: (token, mlm_probability) from the fill-mask model, best first."""
    base = zipf_frequency(original, "en")
    best, best_score = None, 0.0
    for tok, prob in candidates:
        w = tok.strip().lower()
        if (not _WORD.fullmatch(w) or w in STOP or len(w) < 3 or _same_stem(w, original)
                or not same_form(original, w)):
            continue
        freq = zipf_frequency(w, "en")
        if freq < base + MIN_GAIN:
            continue
        score = prob * (freq - base)  # likely in context AND clearly simpler
        if score > best_score:
            best, best_score = w, score
    return best


class LexicalSimplifier:
    def __init__(self, model_name: str = "bert-base-uncased", device: int = 0):
        from transformers import pipeline
        self.fill = pipeline("fill-mask", model=model_name, device=device, top_k=TOP_K)
        self.mask = self.fill.tokenizer.mask_token

    def simplify(self, sentence: str) -> tuple[str, list[tuple[str, str]]]:
        tokens = re.split(r"(\W+)", sentence)
        changes = []
        for i, tok in enumerate(tokens):
            if not is_complex(tok):
                continue
            masked = "".join(tokens[:i] + [self.mask] + tokens[i + 1:])
            # BERT sees the original sentence too (concatenated), which keeps substitutes on-meaning
            preds = self.fill(f"{sentence} [SEP] {masked}" if self.mask == "[MASK]" else masked)
            sub = choose_substitute(tok, [(p["token_str"], p["score"]) for p in preds])
            if sub:
                changes.append((tok, sub))
                tokens[i] = sub
        return "".join(tokens), changes
