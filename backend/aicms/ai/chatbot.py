"""Retrieval-based bilingual chatbot (SRS FR 3.1–3.4, §3.7.2).
Language detection → TF-IDF cosine similarity against intent examples → knowledge-base answer (+ live data).
Confidence < 0.70 → escalate to staff / redirect to a structured form."""
import json
import os
import re
import time
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from .text import features, detect_language, evaluate

HERE = os.path.dirname(__file__)
ESCALATION_THRESHOLD = 0.70
D = json.load(open(os.path.join(HERE, "data", "intents.json"), encoding="utf-8"))
INTENTS, TRAIN, TEST, OOS = D["intents"], D["train"], D["test"], D["out_of_scope"]
_idx = None


def build_index():
    global _idx
    ex = [(intent, lang, text) for intent in INTENTS for lang in ("en", "bm") for text in TRAIN[intent][lang]]
    vec = TfidfVectorizer(analyzer=features, sublinear_tf=True, smooth_idf=True, norm="l2")
    M = vec.fit_transform([e[2] for e in ex])
    labels = np.array([e[0] for e in ex])
    _idx = {"vec": vec, "M": M, "labels": labels}
    return _idx


def recognise(text: str) -> dict:
    """Per-intent score = mean of top-3 cosine similarities; confidence = softmax share × coverage."""
    idx = _idx or build_index()
    q = idx["vec"].transform([text])
    if q.nnz == 0:
        return {"intent": "greeting_general", "confidence": 0.0, "scores": [], "margin": 0.0}
    sims = (idx["M"] @ q.T).toarray().ravel()
    scores = []
    for intent in INTENTS:
        s = np.sort(sims[idx["labels"] == intent])[::-1][:3]
        scores.append((intent, float(s.mean()), float(s[0])))
    scores.sort(key=lambda x: -x[1])
    a = scores[0]
    share = 1.0 / sum(np.exp(12 * (s[1] - a[1])) for s in scores)
    coverage = min(1.0, a[1] / 0.5)
    conf = round(float(0.5 * share + 0.5 * coverage), 2)
    return {"intent": a[0], "confidence": conf, "scores": [{"intent": s[0], "s": round(s[1], 3)} for s in scores],
            "margin": round(a[1] - scores[1][1], 3)}


STATUS_BM = {"New": "Baharu", "Assigned": "Ditugaskan", "In Progress": "Dalam Proses", "Pending Member": "Menunggu Ahli",
             "Resolved": "Selesai", "Closed": "Ditutup", "Cancelled": "Dibatalkan"}
SECTOR_DISCOUNT = {"Government": ("Government servants", "Penjawat awam", 15), "Private": ("Private-sector employees", "Pekerja swasta", 10),
                   "Self-employed": ("Self-employed members", "Ahli bekerja sendiri", 5)}


def respond(message: str, user=None, complaints=(), policies=(), kb=()) -> dict:
    """complaints/policies: lists of dicts already scoped to the user; kb: list of dicts {intent, answer_en, answer_bm, active}."""
    t0 = time.time()
    det = detect_language(message)
    lang = det["lang"]
    r = recognise(message)
    L = lambda en, bm: bm if lang == "bm" else en
    art = next((a for a in kb if a["intent"] == r["intent"] and a.get("active", True)), None)
    kb_text = (art["answer_bm"] if lang == "bm" else art["answer_en"]) if art else ""
    base = {"lang": lang, "mixed": det["mixed"], "intent": r["intent"], "confidence": r["confidence"], "scores": r["scores"]}

    if r["confidence"] < ESCALATION_THRESHOLD:
        return {**base, "escalated": True, "outcome": "Escalated",
                "text": L("I'm not fully sure I understood that. I can connect you to CODEX staff, or you can submit a formal request.",
                          "Maaf, saya kurang pasti maksud anda. Saya boleh hubungkan anda dengan kakitangan CODEX, atau anda boleh hantar permintaan rasmi."),
                "actions": [{"label": L("Talk to staff", "Hubungi staf"), "action": "escalate"},
                            {"label": L("Submit complaint", "Hantar aduan"), "to": "/member/complaints/new"}],
                "ms": round((time.time() - t0) * 1000, 1)}

    text, actions, outcome, escalated = kb_text, [], "Answered", False
    intent = r["intent"]
    if intent == "check_complaint_status":
        m = re.search(r"(cmp)[-\s]?(\d{3,5})", message, re.I)
        if m:
            cid = f"CMP-{m.group(2)}"
            c = next((x for x in complaints if x["id"] == cid), None)
            if c:
                st = STATUS_BM.get(c["status"], c["status"]) if lang == "bm" else c["status"]
                who = (L(", handled by ", ", dikendalikan oleh ") + c["assignee"]) if c.get("assignee") else ""
                text = L(f'Ticket #{c["id"]} — "{c["subject"]}" is currently **{st}**{who}. Last update: {c["updated_label"]}.',
                         f'Tiket #{c["id"]} — "{c["subject"]}" kini berstatus **{st}**{who}. Kemas kini terakhir: {c["updated_label"]}.')
                actions = [{"label": L("Open ticket", "Buka tiket"), "to": f'/member/complaints/{c["id"]}'}]
            else:
                text = L(f"I couldn't find ticket #{cid} under your account. Please check the number.",
                         f"Saya tidak jumpa tiket #{cid} dalam akaun anda. Sila semak nombor tersebut.")
        else:
            open_ = [c for c in complaints if c["status"] not in ("Closed", "Cancelled")][:3]
            if open_:
                text = L("Here are your active tickets:", "Berikut tiket aktif anda:") + "\n" + "\n".join(
                    f'• #{c["id"]} — {c["subject"]} ({STATUS_BM.get(c["status"], c["status"]) if lang == "bm" else c["status"]})' for c in open_)
            else:
                text = L("You have no active complaints right now.", "Anda tiada aduan aktif buat masa ini.")
            if kb_text:
                text += "\n\n" + kb_text
            actions = [{"label": L("Track complaints", "Jejak aduan"), "to": "/member/complaints"}]
    elif intent == "ask_renewal_date":
        if policies:
            text = L("Your Etiqa policies:", "Polisi Etiqa anda:") + "\n" + "\n".join(
                f'• {p["product"]} ({p["policyNo"]}) — {L("renews on", "diperbaharui pada")} {p["renewal_label"]} ({p["daysLeft"]} {L("days", "hari")})' for p in policies)
            text += ("\n\n" + kb_text) if kb_text else ""
        actions = [{"label": L("Start renewal", "Mula pembaharuan"), "to": "/member/insurance/new?type=Renewal"}]
    elif intent == "ask_discount_eligibility":
        s = SECTOR_DISCOUNT.get((user or {}).get("sector"))
        if s:
            text = L(f"Based on your profile ({s[0]}), you may be eligible for up to **{s[2]}%** off eligible Etiqa premiums.",
                     f"Berdasarkan profil anda ({s[1]}), anda mungkin layak sehingga **{s[2]}%** diskaun premium Etiqa yang layak.") + "\n\n" + kb_text
        actions = [{"label": L("View products & discounts", "Lihat produk & diskaun"), "to": "/member/insurance/products"}]
    elif intent == "submit_insurance_enquiry":
        outcome = "Redirected"
        actions = [{"label": L("Open insurance form", "Buka borang insurans"), "to": "/member/insurance/new"}]
    elif intent == "escalate_to_staff":
        escalated, outcome = True, "Escalated"
        actions = [{"label": L("Confirm — notify staff", "Sahkan — maklumkan staf"), "action": "escalate"},
                   {"label": L("Submit complaint", "Hantar aduan"), "to": "/member/complaints/new"}]
    if not text:
        text = L("How can I help with your complaint or insurance today?", "Bagaimana saya boleh bantu dengan aduan atau insurans anda hari ini?")
    return {**base, "text": text.strip(), "actions": actions, "outcome": outcome, "escalated": escalated, "ms": round((time.time() - t0) * 1000, 1)}


def evaluate_chatbot() -> dict:
    build_index()
    y_true = [t[1] for t in TEST]
    res = [recognise(t[0]) for t in TEST]
    y_pred = [r["intent"] for r in res]
    ev = evaluate(y_true, y_pred, INTENTS)
    lang_ok = sum(detect_language(t[0])["lang"] == t[2] for t in TEST) / len(TEST)
    answered = [i for i, r in enumerate(res) if r["confidence"] >= ESCALATION_THRESHOLD]
    oos = [recognise(t) for t in OOS]
    return {**ev, "n": len(TEST), "trainExamples": sum(len(v["en"]) + len(v["bm"]) for v in TRAIN.values()),
            "langAccuracy": lang_ok, "answerRate": len(answered) / len(res),
            "answeredPrecision": (sum(y_pred[i] == y_true[i] for i in answered) / len(answered)) if answered else 0,
            "oosEscalationRate": sum(r["confidence"] < ESCALATION_THRESHOLD for r in oos) / len(oos), "oosN": len(OOS),
            "errors": [{"text": t[0], "expected": t[1], "got": y_pred[i], "conf": res[i]["confidence"]} for i, t in enumerate(TEST) if y_pred[i] != t[1]]}
