"""Stage 3 - meaning verification with natural language inference (proposal Section 3.3, RQ2).

For each (source, output) pair two NLI checks are run:
  forward   premise = source, hypothesis = output
            low entailment / high contradiction -> the output ADDS or CHANGES facts (hallucination)
  backward  premise = output, hypothesis = source
            low entailment -> the output LEAVES OUT information (some loss is expected when simplifying,
            so this score is reported but not used to reject)

Rule (initial thresholds, to be calibrated on judged dev data in later work):
  passed = forward_entailment >= 0.5 and forward_contradiction < 0.5

S5 = a system's outputs after verification: outputs that fail are replaced by the
source sentence (the safe fallback: no simplification, but no wrong meaning either).
"""
NLI_MODEL = "MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli"
ENTAIL_MIN = 0.5
CONTRA_MAX = 0.5


class Verifier:
    def __init__(self, model_name: str = NLI_MODEL, device: str | None = None):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tok = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name).to(self.device).eval()
        labels = {i: l.lower() for i, l in self.model.config.id2label.items()}
        self.i_ent = next(i for i, l in labels.items() if l.startswith("entail"))
        self.i_con = next(i for i, l in labels.items() if l.startswith("contra"))

    def nli(self, premises: list[str], hypotheses: list[str], batch_size: int = 32) -> list[tuple[float, float]]:
        """(entailment, contradiction) probabilities for each pair."""
        out = []
        for i in range(0, len(premises), batch_size):
            enc = self.tok(premises[i:i + batch_size], hypotheses[i:i + batch_size], truncation=True,
                           max_length=512, padding=True, return_tensors="pt").to(self.device)
            with self.torch.no_grad():
                probs = self.model(**enc).logits.softmax(-1).cpu().tolist()
            out += [(p[self.i_ent], p[self.i_con]) for p in probs]
        return out

    def verify(self, sources: list[str], outputs: list[str]) -> list[dict]:
        fwd = self.nli(sources, outputs)
        bwd = self.nli(outputs, sources)
        return [{"entail_fwd": round(f[0], 4), "contra_fwd": round(f[1], 4), "entail_bwd": round(b[0], 4),
                 "passed": decide(f[0], f[1])} for f, b in zip(fwd, bwd)]


def decide(entail_fwd: float, contra_fwd: float) -> bool:
    return entail_fwd >= ENTAIL_MIN and contra_fwd < CONTRA_MAX
