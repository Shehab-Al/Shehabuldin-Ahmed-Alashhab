"""AI complaint classifier (SRS FR 2.2–2.3, NFR 3.2, 7.1, 7.3; §3.7.1).
TF-IDF features → Multinomial Naive Bayes (baseline) and Logistic Regression (deployed, better-calibrated confidence).
Confidence < 0.60 → manual triage. Supports retraining with staff-verified labels (continuous improvement)."""
import json
import os
import threading
import time
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer, CountVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from .text import features, detect_language, evaluate

HERE = os.path.dirname(__file__)
CONFIDENCE_THRESHOLD = 0.60
DATA = json.load(open(os.path.join(HERE, "data", "complaints.json"), encoding="utf-8"))
CATEGORIES = DATA["categories"]
ROUTING = {
    "Payment / Premium": "Finance & Billing desk",
    "Service Delay": "Member Service supervisor",
    "Technical Issue": "IT Support",
    "Insurance / Takaful": "Insurance (Etiqa) desk",
    "General Enquiries": "Front counter",
}
PRIORITY_RULES = [
    (r"(urgent|segera|asap|emergency|kecemasan|hospital|accident|kemalangan|locked|dikunci|fraud|penipuan)", "Urgent"),
    (r"(twice|dua kali|double|berganda|overcharg|berlebihan|rejected|tolak|penalt|refund|bayaran balik|cannot access|tidak dapat akses|expired|tamat)", "High"),
]

_lock = threading.Lock()
_model = None


def _vectorizer():
    return TfidfVectorizer(analyzer=features, sublinear_tf=True, smooth_idf=True, norm="l2")


def train(extra=None, version_note="baseline"):
    """Train on the synthetic dataset (+ optional staff-verified records). Evaluate on the fixed held-out test split."""
    global _model
    t0 = time.time()
    recs = DATA["records"]
    train_recs = [r for r in recs if r["split"] == "train"]
    test_recs = [r for r in recs if r["split"] == "test"]
    extra = [e for e in (extra or []) if e.get("label") in CATEGORIES and e.get("text")]
    Xtr = [r["text"] for r in train_recs] + [e["text"] for e in extra]
    ytr = [r["label"] for r in train_recs] + [e["label"] for e in extra]
    Xte, yte = [r["text"] for r in test_recs], [r["label"] for r in test_recs]

    lr = make_pipeline(_vectorizer(), LogisticRegression(C=50.0, max_iter=3000))
    nb = make_pipeline(CountVectorizer(analyzer=features), MultinomialNB(alpha=1.0))
    lr.fit(Xtr, ytr); nb.fit(Xtr, ytr)

    proba = lr.predict_proba(Xte)
    classes = list(lr.classes_)
    pred = [classes[i] for i in proba.argmax(1)]
    conf = proba.max(1)
    auto = conf >= CONFIDENCE_THRESHOLD
    auto_acc = float(np.mean([p == y for p, y, a in zip(pred, yte, auto) if a])) if auto.any() else 0.0
    cv = cross_val_score(make_pipeline(_vectorizer(), LogisticRegression(C=50.0, max_iter=3000)), Xtr, ytr,
                         cv=StratifiedKFold(5, shuffle=True, random_state=99), scoring="f1_macro")
    vec = lr.named_steps["tfidfvectorizer"]; clf = lr.named_steps["logisticregression"]
    vocab = np.array(vec.get_feature_names_out())
    top = []
    for k, c in enumerate(classes):
        idx = np.argsort(clf.coef_[k])[::-1]
        top.append({"category": c, "terms": [t for t in vocab[idx] if "_" not in t][:6]})

    metrics = {
        "version_note": version_note, "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "train_seconds": round(time.time() - t0, 2),
        "dataset": {"total": len(recs) + len(extra), "train": len(Xtr), "test": len(Xte), "extra_verified": len(extra), "classes": len(CATEGORIES),
                    "bm": sum(r["lang"] == "bm" for r in recs), "en": sum(r["lang"] == "en" for r in recs), "vocab": int(len(vocab))},
        "lr": evaluate(yte, pred, CATEGORIES), "nb": evaluate(yte, list(nb.predict(Xte)), CATEGORIES),
        "cvF1": [float(x) for x in cv], "cvMean": float(cv.mean()),
        "lowConfidenceRate": float((~auto).mean()), "autoAccuracy": auto_acc, "topTerms": top,
        "confidenceHistogram": np.histogram(conf, bins=10, range=(0, 1))[0].tolist(),
    }
    with _lock:
        _model = {"lr": lr, "classes": classes, "metrics": metrics}
    return metrics


def model():
    if _model is None:
        train()
    return _model


def classify(subject: str, description: str, outage: bool = False) -> dict:
    t0 = time.time()
    if outage:
        return {"available": False, "manualTriage": True, "category": None, "confidence": 0.0, "priority": "Normal",
                "routing": "Manual triage queue", "scores": [], "ms": 0, "lang": detect_language(f"{subject} {description}")}
    import re
    m = model()
    text = f"{subject} {subject} {description}"  # subject weighted ×2
    p = m["lr"].predict_proba([text])[0]
    scores = sorted(({"category": c, "p": float(p[i])} for i, c in enumerate(m["classes"])), key=lambda s: -s["p"])
    cat, conf = scores[0]["category"], scores[0]["p"]
    priority = "Low" if cat == "General Enquiries" else "Normal"
    for rx, level in PRIORITY_RULES:
        if re.search(rx, text, re.I):
            priority = level; break
    manual = conf < CONFIDENCE_THRESHOLD
    return {"available": True, "category": cat, "confidence": round(conf, 2), "priority": priority, "manualTriage": manual,
            "routing": "Manual triage queue" if manual else ROUTING[cat], "scores": scores, "lang": detect_language(text),
            "ms": round((time.time() - t0) * 1000, 1)}
