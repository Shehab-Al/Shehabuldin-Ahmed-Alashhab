# AI-Based English Text Simplification for Non-Native English Speakers Using LLMs

**STINK3114 Natural Language Processing - Universiti Utara Malaysia**
Shehabuldin Ahmed Alashhab (297124) - Lecturer: Assoc. Prof. Ts. Dr. Juhaida Abu Bakar

A proficiency-aware simplification pipeline: complexity assessment -> CEFR-conditioned
LLM simplification (A2 / B1 / B2) -> NLI meaning verification -> optional glossary.

## Quick start

```bash
git clone https://github.com/Shehab-Al/shehabuldin-ahmed-alashhab.git
cd shehabuldin-ahmed-alashhab
python -m venv .venv && .venv\Scripts\activate      # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python -m nltk.downloader cmudict                   # needed by textstat for FKGL
python scripts/download_data.py                     # ASSET, WikiLarge, OneStopEnglish -> data/raw/
python scripts/data_stats.py                        # corpus statistics
python scripts/prepare_data.py                      # clean, filter, CEFR-label, split -> data/processed/
```

## Phase 3a - running the LLM systems (S1-S3)

1. Get a free Gemini API key at https://aistudio.google.com/apikey
2. Create a file named `.env` in the project folder (it is git-ignored):
   ```
   GEMINI_API_KEY=your-key-here
   GEMINI_MODEL=gemini-3.5-flash
   ```
3. Run:
   ```bash
   py scripts/run_simplify.py --system S2 --dataset onestopenglish --dry-run    # see the prompt
   py scripts/run_simplify.py --system S2 --dataset onestopenglish --limit 5    # trial
   py scripts/run_simplify.py --system S2 --dataset onestopenglish              # full test set
   ```
Time-limited run (free tier ~500 requests/day): add `--sample` to use the fixed evaluation
sample in `data/test_sample_ids.json` (100 OneStopEnglish + 80 ASSET sentences).
Then score everything: `py scripts/evaluate.py` -> `results/evaluation.md` and `.csv`.

Outputs: `results/outputs/<system>/test_<dataset>.jsonl` (model id, temperature and date saved with each row).
If the free daily quota runs out, run the same command again later; finished rows are skipped.
Few-shot exemplars (S3) are hand-picked from the train split: `prompts/few_shot_examples.json`.

## Phase 3b - GPU part in Google Colab (B2, S4, Stage 3 / S5)

Open `notebooks/phase3_colab.ipynb` in Colab (File -> Open notebook -> GitHub -> paste this repo URL),
set `Runtime -> Change runtime type -> T4 GPU`, and run all cells (~1 hour). It runs:

| Script | System | Method |
|---|---|---|
| `scripts/run_lexical.py` | B2 | BERT fill-mask substitutes for words rarer than Zipf 4.0, frequency-ranked, form-agreeing |
| `scripts/train_lora.py` | S4 | Qwen2.5-1.5B-Instruct + LoRA (r=16, all projections), "Target level: X" control, 600 steps x 16 |
| `scripts/verify.py` | S5 | bidirectional NLI (DeBERTa-v3 MNLI); failed outputs fall back to the source |
| `scripts/evaluate.py` | - | all automatic metrics on the shared evaluation sample |

## Data

Datasets are **not stored in this repository** (licences and size). `download_data.py` fetches them
from the official sources:

| Corpus | Role in the study | Size | Source |
|---|---|---|---|
| WikiLarge | Main training pairs (filtered) | 296,402 train / 992 valid / 359 test | [dress-data](https://github.com/louismartin/dress-data) |
| OneStopEnglish | Level-labelled pairs (Ele->A2, Int->B1, Adv->B2) | 189 articles x 3 levels; 5,994 aligned sentence pairs | [OneStopEnglishCorpus](https://github.com/nishkalavallabhi/OneStopEnglishCorpus) (CC BY-SA 4.0) |
| ASSET | Tuning + reference-based evaluation (no training) | 2,000 valid / 359 test, 10 references each | [facebookresearch/asset](https://github.com/facebookresearch/asset) (CC BY-NC 4.0) |

## Repository layout

```
scripts/download_data.py   fetch corpora                          (Phase 2)
scripts/data_stats.py      descriptive statistics                 (Phase 2)
scripts/prepare_data.py    cleaning, CEFR labels, splits          (Phase 2)
src/data/clean.py          filtering rules and thresholds         (Phase 2)
src/data/cefr.py           CEFR classifier (features + logreg)    (Phase 2)
src/data/loaders.py        unified loaders for the three corpora  (Phase 2)
src/llm.py                 Gemini wrapper (retry, quota, logging) (Phase 3a)
src/pipeline/stages.py     Stage 1-4 of the pipeline (Fig. 1-B)   (Phase 3)
scripts/run_simplify.py    run B1/S1/S2/S3 on a test set          (Phase 3a)
src/baselines/lexical.py   B2 lexical simplification              (Phase 3b)
src/train/lora.py          S4 LoRA fine-tuning + generation       (Phase 3b)
src/pipeline/verify.py     Stage 3 NLI verification               (Phase 3b)
notebooks/phase3_colab.ipynb  runs all GPU steps on free Colab    (Phase 3b)
src/eval/sari.py           SARI (Xu et al. 2016, EASSE convention) (Phase 4)
scripts/evaluate.py        all automatic metrics + Wilcoxon tests  (Phase 4)
prompts/                   prompt templates (proposal Appendix A)
results/                   result tables and figures
```

## Experimental conditions (proposal Section 3.4)

| ID | System |
|---|---|
| B1 | Identity (no change) |
| B2 | Lexical simplification (MLM substitutes + frequency ranking) |
| S1 | Zero-shot LLM, generic "simplify" prompt |
| S2 | Zero-shot LLM, CEFR-conditioned prompt |
| S3 | Few-shot CEFR-conditioned LLM |
| S4 | LoRA fine-tuned open-weight LLM with CEFR control prefix |
| S5 | Best of S2-S4 + verification (+ glossary) |

## Progress

- [x] Phase 1 - Literature review and proposal
- [x] Phase 2 - Data download and loaders
- [x] Phase 2 - Cleaning, filtering, CEFR labelling, train/dev/test splits (see results/data_preparation.md)
- [x] Phase 3a - Complexity assessment, prompting systems S1-S3, identity baseline B1
- [x] Phase 3b - Lexical baseline B2, LoRA fine-tuning S4, NLI verification S5 (code; run in Colab)
- [x] Evaluation script (SARI/FKGL/hard words/significance)
- [ ] Phase 4 - Automatic evaluation, expert rating, reader study
- [ ] Phase 5 - Analysis and final report
