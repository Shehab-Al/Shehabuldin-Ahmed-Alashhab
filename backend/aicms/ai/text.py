"""Shared NLP pre-processing for AI-CMS (SRS §3.7.1 / §3.7.2).
lowercase → strip punctuation → tokenise → BM + EN stop-word removal → light affix stemming → bigrams."""
import re
import unicodedata

EN_STOP = set("""a an the is are was were be been being am i me my mine we our you your he she it its they them their this that these those
to of in on at by for with from as into about over after before up down out off than then so too very can could would should will shall
do does did doing have has had having and or but if because while not no nor just only also any some all each both more most other such own same
what which who whom whose when where why how there here please pls dear sir madam regards""".split())

BM_STOP = set("""saya aku kami kita anda awak dia mereka ini itu tersebut yang dan atau tetapi tapi kerana sebab jika kalau untuk bagi kepada pada di ke dari daripada
dengan oleh dalam atas bawah sudah telah belum masih akan sedang boleh dapat perlu mahu nak hendak ada adalah ialah ia juga lagi sahaja saja pun lah kah tak tidak bukan
sangat amat paling lebih kurang semua setiap beberapa banyak sikit sedikit apa siapa bila bagaimana mana kenapa mengapa macam camne sila encik puan cik tuan""".split())

BM_CUES = BM_STOP | set("""terima kasih salam hai helo tolong selamat pagi petang malam khabar aduan bayaran premium polisi insurans takaful tuntutan pembaharuan baharu
lewat lambat tarikh tamat diskaun sektor kakitangan staf status semak bayar caj berlebihan sistem aplikasi log masuk ralat gagal kemas kini nombor telefon maklumat
pertanyaan soalan bantuan cawangan kaunter menunggu tiada maklum balas dokumen kereta motor perubatan kesihatan hayat harta kerajaan swasta sendiri bekerja mohon
ingin mahu bercakap manusia pegawai jejak tiket""".split())
EN_CUES = EN_STOP | set("""thanks thank hello hi okay good morning complaint payment policy insurance claim renewal renew late delay date discount sector staff status
check pay charged overcharged system app login error failed update number phone information question help branch waiting no reply document car medical health
life property government private self employed want talk human agent track ticket""".split())

_TICKET = re.compile(r"#?(cmp|ins)[-\s]?(\d{3,5})")
_NONWORD = re.compile(r"[^\w\s]|_", re.UNICODE)


def normalise(text: str) -> str:
    t = (text or "").lower()
    t = _TICKET.sub(r" \1ref ", t)
    t = _NONWORD.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()


def tokenize(text: str):
    n = normalise(text)
    return n.split(" ") if n else []


_BM_PREFIX = re.compile(r"^(memper|diper|mempe|meng|meny|mem|men|me|peng|peny|pem|pen|pe|ber|ter|di|ke)(?=[a-z]{4,})")
_BM_SUFFIX = re.compile(r"(kannya|annya|nya|kan|lah|kah|an|i)$")
_EN_SUFFIX = re.compile(r"(ations|ation|ments|ment|ingly|ings|ing|edly|ed|ies|es|s|ly)$")


def stem(w: str) -> str:
    if len(w) <= 4:
        return w
    s = _BM_PREFIX.sub("", w)
    m = _BM_SUFFIX.search(s)
    if m and len(s) - len(m.group(0)) >= 4:
        s = s[: m.start()]
    m = _EN_SUFFIX.search(s)
    if m and len(s) - len(m.group(0)) >= 3:
        s = s[: m.start()] + ("y" if m.group(0) == "ies" else "")
    return s if len(s) >= 3 else w


def preprocess(text: str):
    return [stem(t) for t in tokenize(text) if t not in EN_STOP and t not in BM_STOP]


def features(text: str):
    toks = preprocess(text)
    return toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]


def detect_language(text: str) -> dict:
    """Bilingual BM/EN language detection (langdetect substitute tuned for Malaysian code-switching)."""
    bm = en = 0.0
    for t in tokenize(text):
        in_bm, in_en = t in BM_CUES, t in EN_CUES
        if in_bm and not in_en:
            bm += 1
        elif in_en and not in_bm:
            en += 1
        elif in_bm and in_en:
            bm += 0.3; en += 0.3
        elif re.match(r"^(meng|meny|mem|men|ber|ter|per|di)\w{3,}", t) or re.search(r"\w{3,}(kan|nya|lah)$", t):
            bm += 0.6
        elif re.search(r"\w{3,}(tion|ing|ed|ly)$", t):
            en += 0.6
    lang = "bm" if bm > en else "en"
    mixed = bm >= 1 and en >= 1 and min(bm, en) / max(bm, en) >= 0.35
    return {"lang": lang, "mixed": mixed, "bm": round(bm, 2), "en": round(en, 2)}


def evaluate(y_true, y_pred, labels):
    from sklearn.metrics import confusion_matrix, precision_recall_fscore_support, accuracy_score
    cm = confusion_matrix(y_true, y_pred, labels=labels).tolist()
    p, r, f, s = precision_recall_fscore_support(y_true, y_pred, labels=labels, zero_division=0)
    per = [{"label": l, "precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]), "support": int(s[i])} for i, l in enumerate(labels)]
    return {"accuracy": float(accuracy_score(y_true, y_pred)), "macroF1": float(f.mean()), "per": per, "cm": cm, "labels": labels}
