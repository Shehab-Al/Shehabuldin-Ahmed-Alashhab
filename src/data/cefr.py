"""Sentence-level CEFR classifier (A2 / B1 / B2) trained on OneStopEnglish.

Interpretable readability features + logistic regression. Used to give WikiLarge
targets a CEFR label (proposal Section 3.2). It is NOT the evaluation metric for
RQ1 - evaluating with the same classifier used for labelling would be circular.
"""
import re

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from wordfreq import zipf_frequency

LEVELS = ["A2", "B1", "B2"]
_WORD = re.compile(r"[A-Za-z']+")
_VOWELS = re.compile(r"[aeiouy]+")
_SUBORD = {"which", "who", "whom", "whose", "although", "though", "whereas", "while",
           "because", "since", "unless", "if", "when", "whether", "that", "despite"}

FEATURES = ["n_words", "mean_word_len", "syll_per_word", "share_polysyll",
            "mean_zipf", "min_zipf", "share_zipf_lt3", "share_zipf_lt4",
            "n_commas", "n_subordinators", "type_token_ratio"]


def _syllables(word: str) -> int:
    w = word.lower().rstrip("e")
    return max(1, len(_VOWELS.findall(w)))


def features(sentence: str) -> list[float]:
    words = _WORD.findall(sentence)
    if not words:
        return [0.0] * len(FEATURES)
    low = [w.lower() for w in words]
    syl = [_syllables(w) for w in words]
    z = [zipf_frequency(w, "en") for w in low]
    n = len(words)
    return [
        n,
        sum(map(len, words)) / n,
        sum(syl) / n,
        sum(s >= 3 for s in syl) / n,
        sum(z) / n,
        min(z),
        sum(v < 3 for v in z) / n,
        sum(v < 4 for v in z) / n,
        sentence.count(","),
        sum(w in _SUBORD for w in low),
        len(set(low)) / n,
    ]


def featurize(sentences: list[str]) -> np.ndarray:
    return np.array([features(s) for s in sentences], dtype=float)


def build_model():
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=1.0))
