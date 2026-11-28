"""The four-stage pipeline from the proposal (Section 3.3, Table 2, Figure 1-B).

Stage 1 (complexity) and Stage 2 (simplification, S1-S3) are implemented here.
Stage 3 (NLI verification) and Stage 4 (glossary) are added in Phase 3b.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROMPTS = ROOT / "prompts"
PROCESSED = ROOT / "data" / "processed"
CEFR_TARGETS = ("A2", "B1", "B2")

# System id -> prompt template (Section 3.4)
SYSTEM_PROMPTS = {"S1": "zero_shot_generic", "S2": "zero_shot_cefr", "S3": "few_shot_cefr"}
HARD_WORD_ZIPF = 4.0   # words rarer than this (wordfreq Zipf scale) are flagged as difficult


# Stage 1 ------------------------------------------------------------------
@lru_cache(maxsize=1)
def _cefr_model():
    import joblib
    return joblib.load(PROCESSED / "cefr_classifier.joblib")


def assess_complexity(text: str) -> dict:
    """FKGL, CEFR estimate (classifier from Phase 2) and difficult words."""
    import textstat
    from wordfreq import zipf_frequency

    from src.data import cefr

    words = re.findall(r"[A-Za-z][A-Za-z'-]+", text)
    hard = sorted({w for w in words if not w[0].isupper() and zipf_frequency(w.lower(), "en") < HARD_WORD_ZIPF})
    model = _cefr_model()
    proba = model.predict_proba(cefr.featurize([text]))[0]
    probs = {lvl: float(proba[list(model.classes_).index(lvl)]) for lvl in cefr.LEVELS}
    try:
        fkgl = textstat.flesch_kincaid_grade(text)
    except LookupError:  # NLTK cmudict missing: py -m nltk.downloader cmudict
        fkgl = None
    return {"fkgl": fkgl,
            "cefr_estimate": max(probs, key=probs.get),
            "cefr_probs": probs,
            "hard_words": hard}


# Stage 2 ------------------------------------------------------------------
@lru_cache(maxsize=None)
def _template(name: str) -> str:
    return (PROMPTS / f"{name}.txt").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _examples() -> dict:
    return json.loads((PROMPTS / "few_shot_examples.json").read_text(encoding="utf-8"))


def few_shot_examples(level: str) -> str:
    """Hand-picked exemplars from the TRAIN split (prompts/few_shot_examples.json)."""
    return "\n\n".join(f"Text:\n{e['source']}\n\nSimplified text ({level}):\n{e['target']}"
                       for e in _examples()[level])


def build_prompt(text: str, level: str, system: str) -> str:
    if system not in SYSTEM_PROMPTS:
        raise ValueError(f"Unknown LLM system {system}; choose from {list(SYSTEM_PROMPTS)}")
    examples = few_shot_examples(level) if system == "S3" else ""
    return _template(SYSTEM_PROMPTS[system]).format(text=text, level=level, examples=examples)


def clean_output(raw: str) -> str:
    """Strip labels or quotes some models add around the answer."""
    out = re.sub(r"^\s*(simplified text( \([ABC][12]\))?|output)\s*:\s*", "", raw.strip(), flags=re.I)
    if len(out) > 1 and out[0] == out[-1] and out[0] in "\"'":
        out = out[1:-1]
    return out.strip()


def simplify(text: str, level: str, system: str, llm) -> str:
    """S1-S3 with a proprietary LLM. S4 (LoRA) runs in Colab - see Phase 3b."""
    return clean_output(llm.generate(build_prompt(text, level, system)))


# Stage 3 / 4 --------------------------------------------------------------
def verify(source: str, output: str) -> dict:
    """Phase 3b (Colab): bidirectional NLI + BERTScore. See proposal Section 3.3."""
    raise NotImplementedError


def glossary(output: str, hard_words: list[str], level: str) -> dict[str, str]:
    """Phase 3b: short definitions for technical terms that had to stay."""
    raise NotImplementedError
