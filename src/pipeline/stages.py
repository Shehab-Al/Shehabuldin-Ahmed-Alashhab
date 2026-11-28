"""The four-stage pipeline from the proposal (Section 3.3, Table 2, Figure 1-B).

Skeleton only: each function states its contract so it can be implemented in Phase 3.
"""
from pathlib import Path

PROMPTS = Path(__file__).resolve().parents[2] / "prompts"
CEFR_TARGETS = ("A2", "B1", "B2")


# Stage 1 ------------------------------------------------------------------
def assess_complexity(text: str) -> dict:
    """Return {'fkgl': float, 'cefr_estimate': str, 'hard_words': list[str]}.

    TODO (Phase 3): FKGL via textstat; hard words via a word-frequency threshold
    (e.g. `wordfreq` Zipf < 3.5); CEFR estimate via a classifier trained on
    OneStopEnglish levels or an LLM prompt.
    """
    raise NotImplementedError


# Stage 2 ------------------------------------------------------------------
def build_prompt(text: str, level: str, mode: str = "zero_shot_cefr", examples: str = "") -> str:
    """Fill a template from prompts/. mode: zero_shot_generic | zero_shot_cefr | few_shot_cefr."""
    template = (PROMPTS / f"{mode}.txt").read_text(encoding="utf-8")
    return template.format(text=text, level=level, examples=examples)


def simplify(text: str, level: str, system: str = "S2") -> str:
    """Systems S1-S4 from Section 3.4. TODO (Phase 3): call the LLM / LoRA model."""
    raise NotImplementedError


# Stage 3 ------------------------------------------------------------------
def verify(source: str, output: str) -> dict:
    """Return {'entail_fwd', 'entail_bwd', 'bertscore', 'passed'}.

    Check BOTH directions:
      source -> output  catches added/changed facts (hallucination)
      output -> source  low coverage signals information loss
    Thresholds are calibrated on a judged dev set (Section 3.3).
    TODO (Phase 3): e.g. 'microsoft/deberta-large-mnli' + bert_score.
    """
    raise NotImplementedError


# Stage 4 ------------------------------------------------------------------
def glossary(output: str, hard_words: list[str], level: str) -> dict[str, str]:
    """Short definitions for technical terms that had to stay. Optional stage."""
    raise NotImplementedError
