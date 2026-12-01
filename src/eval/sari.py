"""SARI (Xu et al., 2016, TACL 4:401-415).

Sentence-level SARI averaged over the corpus: n-grams 1-4, F1 for keep and add,
precision only for delete (original STAR.py formulas). Empty operations score 0,
as in EASSE (Alva-Manchego et al., 2019), so the identity baseline is not rewarded
for "deleting nothing" - identity on ASSET test scores ~20.7, matching EASSE. Text is lower-cased and tokenised (13a-style) first.
Returns values on a 0-100 scale.
"""
import re
from collections import Counter

_TOK = re.compile(r"\w+|[^\w\s]")


def tokenize(s: str) -> list[str]:
    return _TOK.findall(s.lower())


def _ngrams(tokens, n):
    return [" ".join(tokens[i:i + n]) for i in range(len(tokens) - n + 1)]


def _sari_ngram(sgrams, cgrams, rgramslist, numref):
    rgramsall = [g for rg in rgramslist for g in rg]
    rgramcounter = Counter(rgramsall)
    sgramcounter = Counter(sgrams)
    sgramcounter_rep = Counter({k: v * numref for k, v in sgramcounter.items()})
    cgramcounter = Counter(cgrams)
    cgramcounter_rep = Counter({k: v * numref for k, v in cgramcounter.items()})

    # KEEP
    keepgramcounter_rep = sgramcounter_rep & cgramcounter_rep
    keepgramcountergood_rep = keepgramcounter_rep & rgramcounter
    keepgramcounterall_rep = sgramcounter_rep & rgramcounter
    keeptmpscore1 = keeptmpscore2 = 0
    for k in keepgramcounter_rep:
        keeptmpscore1 += keepgramcountergood_rep[k] / keepgramcounter_rep[k]
        keeptmpscore2 += keepgramcountergood_rep[k]
    keepscore_precision = keeptmpscore1 / len(keepgramcounter_rep) if keepgramcounter_rep else 0
    keepscore_recall = keeptmpscore2 / sum(keepgramcounterall_rep.values()) if keepgramcounterall_rep else 0
    keepscore = 0
    if keepscore_precision > 0 or keepscore_recall > 0:
        keepscore = 2 * keepscore_precision * keepscore_recall / (keepscore_precision + keepscore_recall)

    # DELETION (precision only)
    delgramcounter_rep = sgramcounter_rep - cgramcounter_rep
    delgramcountergood_rep = delgramcounter_rep - rgramcounter
    deltmpscore1 = 0
    for k in delgramcounter_rep:
        deltmpscore1 += delgramcountergood_rep[k] / delgramcounter_rep[k]
    delscore_precision = deltmpscore1 / len(delgramcounter_rep) if delgramcounter_rep else 0

    # ADDITION
    addgramcounter = set(cgramcounter) - set(sgramcounter)
    addgramcountergood = addgramcounter & set(rgramcounter)
    addgramcounterall = set(rgramcounter) - set(sgramcounter)
    addscore_precision = len(addgramcountergood) / len(addgramcounter) if addgramcounter else 0
    addscore_recall = len(addgramcountergood) / len(addgramcounterall) if addgramcounterall else 0
    addscore = 0
    if addscore_precision > 0 or addscore_recall > 0:
        addscore = 2 * addscore_precision * addscore_recall / (addscore_precision + addscore_recall)
    return keepscore, delscore_precision, addscore


def sentence_sari(source: str, output: str, references: list[str]) -> dict:
    s, c = tokenize(source), tokenize(output)
    refs = [tokenize(r) for r in references]
    keep, dele, add = [], [], []
    for n in range(1, 5):
        k, d, a = _sari_ngram(_ngrams(s, n), _ngrams(c, n), [_ngrams(r, n) for r in refs], len(refs))
        keep.append(k); dele.append(d); add.append(a)
    k, d, a = sum(keep) / 4, sum(dele) / 4, sum(add) / 4
    return {"sari": 100 * (k + d + a) / 3, "keep": 100 * k, "del": 100 * d, "add": 100 * a}


def corpus_sari(sources, outputs, references_list) -> dict:
    scores = [sentence_sari(s, o, r) for s, o, r in zip(sources, outputs, references_list)]
    return {k: sum(x[k] for x in scores) / len(scores) for k in scores[0]}
