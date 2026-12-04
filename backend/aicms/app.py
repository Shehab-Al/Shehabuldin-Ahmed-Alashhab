"""AI-CMS REST API (Flask). Implements the SRS endpoints: /api/auth, /api/complaints, /api/classify, /api/chat, /api/insurance, /api/admin…
Serves the built React front-end from ./static so one service hosts the whole system."""
import csv
import io
import os
import re
import secrets
import smtplib
import threading
from datetime import timedelta
from email.message import EmailMessage
from functools import wraps

import bcrypt
import jwt
from flask import Flask, jsonify, request, g, send_from_directory, Response, abort
from sqlalchemy import func

from .models import (db, now, iso, User, Category, Attachment, Complaint, ComplaintEvent, ComplaintMessage, Policy, InsuranceRequest, InsuranceNote,
                     InsuranceEvent, KBArticle, NotificationTemplate, Notification, OutboxEmail, ChatSession, ChatMessage, AuditLog, Setting,
                     OtpChallenge, ModelVersion, StudySession)
from .ai import classifier, chatbot
from . import seed as seeder

COMPLAINT_FLOW = {"New": ["Assigned"], "Assigned": ["In Progress", "Pending Member"], "In Progress": ["Pending Member", "Resolved"],
                  "Pending Member": ["In Progress"], "Resolved": ["Closed", "In Progress"], "Closed": [], "Cancelled": []}
INSURANCE_FLOW = {"New": ["In Progress", "Pending Member"], "In Progress": ["Pending Member", "Resolved"], "Pending Member": ["In Progress"], "Resolved": ["Closed"], "Closed": []}
STBM = {"New": "Baharu", "Assigned": "Ditugaskan", "In Progress": "Dalam Proses", "Pending Member": "Menunggu Ahli", "Resolved": "Selesai", "Closed": "Ditutup", "Cancelled": "Dibatalkan"}
PRBM = {"Motor Takaful": "Takaful Motor", "Medical & Health": "Perubatan & Kesihatan", "Family Takaful": "Takaful Keluarga", "General / Property": "Am / Harta"}
MAX_UPLOAD = 5 * 1024 * 1024
ALLOWED_MIME = {"application/pdf", "image/jpeg", "image/png"}


class ApiError(Exception):
    def __init__(self, msg, code=400, **extra):
        self.msg, self.code, self.extra = msg, code, extra


def create_app(test_config=None):
    static = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
    app = Flask(__name__, static_folder=static, static_url_path="/")
    url = os.environ.get("DATABASE_URL", "sqlite:///" + os.path.join(os.path.dirname(os.path.dirname(__file__)), "aicms.db"))
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    app.config.update(SQLALCHEMY_DATABASE_URI=url, SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
                      SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"), MAX_CONTENT_LENGTH=MAX_UPLOAD + 1024 * 64,
                      DEMO_MODE=os.environ.get("DEMO_MODE", "true").lower() == "true", TOKEN_HOURS=8)
    if test_config:
        app.config.update(test_config)
    db.init_app(app)

    with app.app_context():
        # Several server workers may start at once on an empty database: a PostgreSQL advisory lock
        # makes sure exactly one of them creates the tables and the demo data.
        is_pg = db.engine.dialect.name == "postgresql"
        conn = db.engine.connect() if is_pg else None
        try:
            if is_pg:
                conn.execute(db.text("SELECT pg_advisory_lock(424242)"))
            db.create_all()
            if not User.query.first():
                seeder.seed_all()
            _bootstrap_model()
        finally:
            if is_pg:
                conn.execute(db.text("SELECT pg_advisory_unlock(424242)")); conn.close()

    # ------------------------------------------------------------------ helpers
    @app.errorhandler(ApiError)
    def _api_err(e):
        return jsonify({"error": e.msg, **e.extra}), e.code

    @app.errorhandler(413)
    def _too_big(e):
        return jsonify({"error": "File is larger than 5 MB."}), 413

    def setting(key, default=None):
        s = db.session.get(Setting, key)
        return s.value if s else default

    def set_setting(key, value):
        s = db.session.get(Setting, key)
        if s: s.value = value
        else: db.session.add(Setting(key=key, value=value))

    def body():
        return request.get_json(silent=True) or {}

    def audit(action, target, user=None):
        u = user if user is not None else getattr(g, "user", None)
        db.session.add(AuditLog(user=u.short if u else "System", role={"member": "Member", "staff": "Staff", "admin": "Admin"}.get(u.role) if u else "System",
                                action=action, target=target, ip=request.headers.get("X-Forwarded-For", request.remote_addr)))

    def send_email(to, subject, text):
        """Send via SMTP when SMTP_HOST is configured; otherwise record the e-mail in the outbox (demo/testing)."""
        rec = OutboxEmail(to=to, subject=subject, body=text, status="simulated")
        db.session.add(rec)
        host = os.environ.get("SMTP_HOST")
        if host:
            try:
                msg = EmailMessage(); msg["From"] = os.environ.get("SMTP_FROM", "no-reply@aicms.codex.my"); msg["To"] = to; msg["Subject"] = subject; msg.set_content(text)
                with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", 587)), timeout=8) as s:
                    s.starttls(); s.login(os.environ.get("SMTP_USER", ""), os.environ.get("SMTP_PASS", "")); s.send_message(msg)
                rec.status = "sent"
            except Exception:
                rec.status = "failed"

    def template(key):
        return NotificationTemplate.query.filter_by(key=key).first()

    def fill(s, **kw):
        return re.sub(r"\{(\w+)\}", lambda m: str(kw.get(m.group(1), m.group(0))), s or "")

    def notify(user, kind, title, body_, link, bm=None, tpl=None, **vars_):
        db.session.add(Notification(user_id=user.id, kind=kind, title=title, body=body_, title_bm=(bm or {}).get("title"), body_bm=(bm or {}).get("body"), link=link))
        t = template(tpl) if tpl else None
        if t and t.active and "Email" in (t.channel or "") and "Email" in (user.notif_pref or "Email"):
            send_email(user.email, fill(t.subject, name=user.name, **vars_), fill(t.body_bm if user.pref_lang == "Bahasa Malaysia" else t.body_en, name=user.name, **vars_))

    def alloc(key, floor=0):
        """Atomically allocate the next number for `key` (row-locked with SELECT … FOR UPDATE, safe under many workers)."""
        row = db.session.query(Setting).filter_by(key="seq").with_for_update().one()
        v = dict(row.value or {}); v[key] = max(int(v.get(key, 0)), floor) + 1; row.value = v
        db.session.flush()
        return v[key]

    def next_id(model, prefix, start):
        ids = [int(x[0].split("-")[1]) for x in db.session.query(model.id).filter(model.id.like(prefix + "-%")).all()]
        ids = [i for i in ids if i < 5000]  # usability-study tickets (CMP-5001…) use their own range
        mode = db.session.get(Setting, "mode")
        if mode and mode.value == "live":
            start = 0
        return f"{prefix}-{alloc(prefix.lower(), max(ids + [start])):04d}"

    def make_token(u):
        return jwt.encode({"sub": u.id, "role": u.role, "exp": now() + timedelta(hours=app.config["TOKEN_HOURS"])}, app.config["SECRET_KEY"], algorithm="HS256")

    def auth(*roles):
        def deco(fn):
            @wraps(fn)
            def wrapper(*a, **kw):
                h = request.headers.get("Authorization", "")
                if not h.startswith("Bearer "):
                    raise ApiError("Authentication required.", 401)
                try:
                    claims = jwt.decode(h[7:], app.config["SECRET_KEY"], algorithms=["HS256"])
                except jwt.PyJWTError:
                    raise ApiError("Session expired. Please sign in again.", 401)
                u = db.session.get(User, claims["sub"])
                if not u or u.status != "Active":
                    raise ApiError("Account not available.", 401)
                if roles and u.role not in roles:
                    raise ApiError("Your role does not have access to this resource.", 403)
                g.user = u
                return fn(*a, **kw)
            return wrapper
        return deco

    def is_staff():
        return g.user.role in ("staff", "admin")

    def get_attachment(aid, owner_check=True):
        if not aid: return None
        a = db.session.get(Attachment, int(aid))
        if not a or (owner_check and a.owner_id != g.user.id and not is_staff()):
            raise ApiError("Attachment not found.", 404)
        return a

    # ------------------------------------------------------------------ auth (UC_ACC_01)
    @app.post("/api/auth/login")
    def login():
        b = body(); email = (b.get("email") or "").strip().lower()
        u = User.query.filter(func.lower(User.email) == email).first()
        if u and u.locked_until and u.locked_until > now():
            raise ApiError("Too many failed attempts. Try again in a few minutes.", 429)
        if not u or not bcrypt.checkpw((b.get("password") or "").encode(), u.password_hash.encode()):
            if u:
                u.failed_logins = (u.failed_logins or 0) + 1
                if u.failed_logins >= 5:
                    u.locked_until, u.failed_logins = now() + timedelta(minutes=5), 0
                audit("Failed login", email, u); db.session.commit()
            raise ApiError("Invalid email or password.", 401)
        if u.status != "Active":
            raise ApiError("This account is inactive. Please contact CODEX.", 403)
        u.failed_logins = 0
        if u.role != "member" and setting("otpForStaff", True):
            code = f"{secrets.randbelow(900000) + 100000}"
            ch = OtpChallenge(id=secrets.token_hex(16), user_id=u.id, code_hash=bcrypt.hashpw(code.encode(), bcrypt.gensalt(rounds=6)).decode(), expires=now() + timedelta(minutes=5))
            db.session.add(ch)
            t = template("otp"); send_email(u.email, t.subject if t else "Your AI-CMS verification code", fill(t.body_en if t else "Code: {code}", code=code))
            db.session.commit()
            out = {"otpRequired": True, "challenge": ch.id, "email": u.email}
            if app.config["DEMO_MODE"]:
                out["demoCode"] = code  # shown on screen in demo/testing deployments only
            return jsonify(out)
        return jsonify(_session_for(u))

    def _session_for(u):
        audit("Logged in", u.email, u)
        # FR 4.4 — renewal reminders (≤ 30 days) generated at login if not yet sent
        if u.role == "member":
            for p in Policy.query.filter_by(member_id=u.id).all():
                n = (p.renewal.date() - now().date()).days
                if 0 <= n <= 30 and not Notification.query.filter(Notification.user_id == u.id, Notification.kind == "renewal", Notification.title.like(f"{p.product}%")).first():
                    notify(u, "renewal", f"{p.product} renews in {n} days", f"Your Etiqa {p.product} ({p.policy_no}) renews soon. Renew early to stay covered.", "/member/insurance",
                           {"title": f"{PRBM.get(p.product, p.product)} diperbaharui dalam {n} hari", "body": f"{PRBM.get(p.product, p.product)} Etiqa anda ({p.policy_no}) akan diperbaharui tidak lama lagi."},
                           tpl="renewal_reminder", product=p.product, days=n, policy=p.policy_no, date=p.renewal.strftime("%d %b %Y"))
        db.session.commit()
        return {"token": make_token(u), "user": u.to_dict()}

    @app.post("/api/auth/verify-otp")
    def verify_otp():
        b = body(); ch = db.session.get(OtpChallenge, b.get("challenge") or "")
        if not ch or ch.expires < now():
            raise ApiError("Code expired. Please request a new code.", 400)
        ch.attempts += 1
        if ch.attempts > 5:
            db.session.delete(ch); db.session.commit(); raise ApiError("Too many attempts. Please sign in again.", 429)
        if not bcrypt.checkpw((b.get("code") or "").encode(), ch.code_hash.encode()):
            db.session.commit(); raise ApiError("Incorrect code. Please try again.", 400)
        u = db.session.get(User, ch.user_id); db.session.delete(ch)
        return jsonify(_session_for(u))

    @app.post("/api/auth/resend-otp")
    def resend_otp():
        ch = db.session.get(OtpChallenge, body().get("challenge") or "")
        if not ch: raise ApiError("Please sign in again.", 400)
        code = f"{secrets.randbelow(900000) + 100000}"
        ch.code_hash, ch.expires, ch.attempts = bcrypt.hashpw(code.encode(), bcrypt.gensalt(rounds=6)).decode(), now() + timedelta(minutes=5), 0
        u = db.session.get(User, ch.user_id); send_email(u.email, "Your AI-CMS verification code", f"Your AI-CMS verification code is {code}.")
        db.session.commit()
        return jsonify({"ok": True, **({"demoCode": code} if app.config["DEMO_MODE"] else {})})

    @app.post("/api/auth/register")
    def register():
        b = body()
        name, email, phone, member_no, sector, pw = (b.get(k, "").strip() for k in ("name", "email", "phone", "memberNo", "sector", "password"))
        if len(name) < 3 or not re.match(r"^\S+@\S+\.\S+$", email) or len(pw) < 8 or not re.match(r"^CODEX-\d{6}$", member_no, re.I) or sector not in ("Government", "Private", "Self-employed"):
            raise ApiError("Please complete all fields correctly.")
        if User.query.filter(func.lower(User.email) == email.lower()).first():
            raise ApiError("An account with this email already exists.", 409)
        uid = alloc("user")
        parts = name.split()
        u = User(id=f"U-{uid}", name=name, short=f"{parts[0][0]}. {parts[-1]}", email=email.lower(), phone=phone, member_no=member_no.upper(), sector=sector,
                 role="member", password_hash=seeder.hashpw(pw))
        db.session.add(u); db.session.flush()
        notify(u, "info", "Welcome to AI-CMS", "Your member account is ready.", "/member", {"title": "Selamat datang ke AI-CMS", "body": "Akaun ahli anda sudah sedia."})
        audit("Registered member account", email, u); db.session.commit()
        return jsonify({"ok": True}), 201

    @app.post("/api/auth/forgot")
    def forgot():
        email = (body().get("email") or "").strip().lower()
        u = User.query.filter(func.lower(User.email) == email).first()
        if u:
            t = template("password_reset"); send_email(u.email, t.subject, fill(t.body_en, link=f"{request.host_url}#/reset?token={secrets.token_urlsafe(16)}"))
        audit("Requested password reset", email, u); db.session.commit()
        return jsonify({"ok": True})  # same answer either way (no account enumeration)

    @app.post("/api/auth/change-password")
    @auth()
    def change_password():
        b = body()
        if not bcrypt.checkpw((b.get("current") or "").encode(), g.user.password_hash.encode()):
            raise ApiError("Current password is incorrect.")
        if len(b.get("next") or "") < 8:
            raise ApiError("At least 8 characters.")
        g.user.password_hash = seeder.hashpw(b["next"]); audit("Changed password", g.user.email); db.session.commit()
        return jsonify({"ok": True})

    @app.patch("/api/me")
    @auth()
    def update_me():
        b = body()
        if "email" in b and not re.match(r"^\S+@\S+\.\S+$", b["email"]):
            raise ApiError("Invalid email")
        for k, attr in (("name", "name"), ("email", "email"), ("phone", "phone"), ("prefLang", "pref_lang"), ("notifPref", "notif_pref"), ("sector", "sector")):
            if k in b: setattr(g.user, attr, b[k])
        audit("Updated profile", g.user.email); db.session.commit()
        return jsonify(g.user.to_dict())

    # ------------------------------------------------------------------ bootstrap (role-scoped snapshot used by the UI; polled for live updates)
    @app.get("/api/bootstrap")
    @auth()
    def bootstrap():
        u = g.user; staff = is_staff()
        cq = Complaint.query if staff else Complaint.query.filter_by(member_id=u.id)
        iq = InsuranceRequest.query if staff else InsuranceRequest.query.filter_by(member_id=u.id)
        sq = ChatSession.query if staff else ChatSession.query.filter_by(user_id=u.id)
        users = User.query.filter_by(is_study=False).all() if staff else [u]
        out = {
            "me": u.to_dict(),
            "users": [x.to_dict(full=u.role == "admin" or x.id == u.id) for x in users] + ([s.to_dict(False) for s in User.query.filter_by(is_study=True).all()] if staff else []),
            "complaints": [c.to_dict(internal=staff) for c in cq.order_by(Complaint.created.desc()).all()],
            "insurance": [r.to_dict() for r in iq.order_by(InsuranceRequest.created.desc()).all()],
            "policies": [p.to_dict() for p in (Policy.query if staff else Policy.query.filter_by(member_id=u.id)).all()],
            "categories": [c.to_dict() for c in Category.query.order_by(Category.id).all()],
            "sessions": [s.to_dict() for s in sq.order_by(ChatSession.started.desc()).limit(200 if staff else 20).all()],
            "notifications": [n.to_dict() for n in Notification.query.filter_by(user_id=u.id).order_by(Notification.at.desc()).limit(100).all()],
            "settings": {"aiOutage": setting("aiOutage", False), "otpForStaff": setting("otpForStaff", True), "demoMode": app.config["DEMO_MODE"]},
            "staffList": [x.short for x in User.query.filter_by(role="staff", status="Active").all()],
        }
        if staff:
            out["kb"] = [a.to_dict() for a in KBArticle.query.order_by(KBArticle.id).all()]
            out["study"] = [s.to_dict() for s in StudySession.query.filter(StudySession.finished.isnot(None)).order_by(StudySession.id).all()]
        if u.role == "admin":
            out["templates"] = [t.to_dict() for t in NotificationTemplate.query.order_by(NotificationTemplate.id).all()]
            out["audit"] = [a.to_dict() for a in AuditLog.query.order_by(AuditLog.at.desc()).limit(500).all()]
            out["outbox"] = [o.to_dict() for o in OutboxEmail.query.order_by(OutboxEmail.at.desc()).limit(200).all()]
            out["modelVersions"] = [m.to_dict() for m in ModelVersion.query.order_by(ModelVersion.id.desc()).all()]
        return jsonify(out)

    # ------------------------------------------------------------------ uploads
    @app.post("/api/uploads")
    @auth()
    def upload():
        f = request.files.get("file")
        if not f: raise ApiError("No file.")
        data = f.read()
        if len(data) > MAX_UPLOAD: raise ApiError("File is larger than 5 MB.", 413)
        mime = f.mimetype or ""
        sig_ok = data[:4] == b"%PDF" or data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n"
        if mime not in ALLOWED_MIME or not sig_ok:
            raise ApiError("Only PDF, JPG or PNG files are accepted.", 415)
        a = Attachment(owner_id=g.user.id, filename=os.path.basename(f.filename or "file")[:200], mime=mime, size=len(data), data=data)
        db.session.add(a); db.session.commit()
        return jsonify(a.to_dict()), 201

    @app.get("/api/uploads/<int:aid>")
    def download(aid):
        token = request.args.get("t") or request.headers.get("Authorization", "")[7:]
        try:
            claims = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
        except jwt.PyJWTError:
            abort(401)
        u = db.session.get(User, claims["sub"]); a = db.session.get(Attachment, aid)
        if not a or not u or (a.owner_id != u.id and u.role == "member"):
            abort(404)
        return Response(a.data, mimetype=a.mime, headers={"Content-Disposition": f'inline; filename="{a.filename}"', "X-Content-Type-Options": "nosniff"})

    # ------------------------------------------------------------------ AI (classify preview)
    @app.post("/api/classify")
    @auth()
    def classify_preview():
        b = body()
        return jsonify(classifier.classify(b.get("subject", ""), b.get("description", ""), outage=setting("aiOutage", False)))

    # ------------------------------------------------------------------ complaints (UC_COM_01/02)
    @app.post("/api/complaints")
    @auth("member")
    def create_complaint():
        b = body(); subject, desc = (b.get("subject") or "").strip(), (b.get("description") or "").strip()
        if len(subject) < 5 or len(desc) < 20:
            raise ApiError("Subject (min. 5) and description (min. 20 characters) are required.")
        att = get_attachment(b.get("attachmentId"))
        ai = classifier.classify(subject, desc, outage=setting("aiOutage", False))
        cid = next_id(Complaint, "CMP", 1043)
        cat = ai["category"] if ai["available"] else "Unclassified"
        sla = (Category.query.filter_by(name=cat).first() or Category(sla=5)).sla
        c = Complaint(id=cid, member_id=g.user.id, subject=subject[:200], description=desc[:5000], lang=b.get("lang", "en"), category=cat, ai_category=ai["category"],
                      confidence=ai["confidence"], ai_available=ai["available"], scores=[{"c": s["category"], "p": round(s["p"], 3)} for s in ai["scores"]],
                      ai_ms=ai["ms"], routing=ai["routing"], priority=ai["priority"], manual_triage=ai["manualTriage"], attachment=att, due_at=now() + timedelta(days=sla))
        c.events = [ComplaintEvent(status="New", by="System")]
        db.session.add(c); db.session.flush()
        notify(g.user, "status", f"Complaint #{cid} received", f'We have received "{subject}". You will be notified when the status changes.', f"/member/complaints/{cid}",
               {"title": f"Aduan #{cid} diterima", "body": f'Kami telah menerima "{subject}". Anda akan dimaklumkan apabila status berubah.'}, tpl="complaint_received", ticket=f"#{cid}")
        for s in User.query.filter_by(role="staff", status="Active").all():
            db.session.add(Notification(user_id=s.id, kind="status", title=f"New complaint #{cid}" + (" (manual triage)" if ai["manualTriage"] else ""), body=subject, link=f"/staff/complaints/{cid}"))
        audit("Submitted complaint", "#" + cid); db.session.commit()
        return jsonify(c.to_dict(internal=False)), 201

    def _complaint(cid):
        c = db.session.get(Complaint, cid)
        if not c or (g.user.role == "member" and c.member_id != g.user.id):
            raise ApiError("Complaint not found.", 404)
        return c

    def _set_status(c, status):
        c.status = status; c.events.append(ComplaintEvent(status=status, by=g.user.short))
        if status == "Resolved": c.resolved_at = now()

    @app.post("/api/complaints/<cid>/reply")
    @auth("member")
    def member_reply(cid):
        c = _complaint(cid); text = (body().get("text") or "").strip()
        if not text: raise ApiError("Reply is empty.")
        if c.status in ("Closed", "Cancelled"): raise ApiError("This complaint is closed.")
        c.messages.append(ComplaintMessage(by=g.user.short, role="member", text=text[:4000])); c.updated = now()
        if c.status == "Pending Member": _set_status(c, "In Progress")
        audit("Replied to complaint", "#" + cid); db.session.commit()
        return jsonify(c.to_dict(internal=False))

    @app.post("/api/complaints/<cid>/feedback")
    @auth("member")
    def feedback(cid):
        c = _complaint(cid); b = body()
        if c.status not in ("Resolved", "Closed"): raise ApiError("Feedback can be given once the complaint is resolved.")
        r = int(b.get("rating") or 0)
        if not 1 <= r <= 5: raise ApiError("Rating must be 1–5.")
        c.csat, c.csat_comment = r, (b.get("comment") or "")[:500]
        audit(f"Rated service {r}/5", "#" + cid); db.session.commit()
        return jsonify(c.to_dict(internal=False))

    @app.patch("/api/complaints/<cid>")
    @auth("staff", "admin")
    def update_complaint(cid):
        c = _complaint(cid); b = body(); orig = c.status
        status = b.get("status")
        if status and status != orig:
            ok = g.user.role == "admin" if status == "Cancelled" else status in COMPLAINT_FLOW.get(orig, [])
            if not ok: raise ApiError(f"Invalid transition: {orig} → {status}", 409)
        if b.get("category") and b["category"] != c.category:
            if b["category"] != "Unclassified" and not Category.query.filter_by(name=b["category"]).first(): raise ApiError("Unknown category.")
            c.category, c.manual_triage, c.overridden = b["category"], False, True
            c.verified_label = b["category"] if b["category"] in classifier.CATEGORIES else None
            audit(f"Overrode AI category → {b['category']}", "#" + cid)
        if b.get("confirmCategory") and c.category in classifier.CATEGORIES:
            c.verified_label, c.manual_triage = c.category, False
        if b.get("priority"): c.priority = b["priority"]
        if "assignee" in b and (b["assignee"] or None) != c.assignee:
            c.assignee = b["assignee"] or None
            if c.assignee and c.status == "New": _set_status(c, "Assigned")
        if status and status != orig and status != c.status: _set_status(c, status)
        if b.get("note"): c.messages.append(ComplaintMessage(by=g.user.short, role=g.user.role, internal=True, text=b["note"][:4000]))
        if b.get("reply"): c.messages.append(ComplaintMessage(by=g.user.short, role=g.user.role, text=b["reply"][:4000]))
        if c.status in ("Resolved", "Closed") and not c.verified_label and c.category in classifier.CATEGORIES:
            c.verified_label = c.category  # resolution confirms the category → training signal
        c.updated = now()
        changed = c.status != orig
        notify(c.member, "status", f"Complaint #{cid} is {c.status}", f"{g.user.short}: {b['reply']}" if b.get("reply") else f'Your complaint "{c.subject}" was updated.',
               f"/member/complaints/{cid}", {"title": f"Aduan #{cid} kini {STBM.get(c.status, c.status)}", "body": f"{g.user.short}: {b['reply']}" if b.get("reply") else f'Aduan anda "{c.subject}" telah dikemas kini.'},
               tpl="status_changed" if changed else None, ticket=f"#{cid}", status=c.status)
        audit(f"Updated status → {c.status}" if changed else "Updated complaint", "#" + cid); db.session.commit()
        return jsonify(c.to_dict())

    # ------------------------------------------------------------------ insurance (UC_INS_01/02)
    @app.post("/api/insurance")
    @auth("member")
    def create_insurance():
        b = body()
        if b.get("type") not in ("Renewal", "Enquiry", "Claim follow-up") or not b.get("product") or len((b.get("details") or "").strip()) < 10:
            raise ApiError("Please complete the required fields.")
        ref = (b.get("policyRef") or "").strip().upper()
        if ref and not re.match(r"^ETQ-\d{4}-\d{5}$", ref): raise ApiError("Policy reference format: ETQ-2025-00231.")
        flagged = not ref and b["type"] != "Enquiry"
        rid = next_id(InsuranceRequest, "INS", 312)
        r = InsuranceRequest(id=rid, member_id=g.user.id, type=b["type"], product=b["product"], policy_ref=ref, sector=b.get("sector"), details=b["details"][:4000],
                             contact=b.get("contact", "Email"), status="Pending Member" if flagged else "New", flagged=flagged, outcome="Policy details incomplete" if flagged else "")
        r.events = [InsuranceEvent(status="New")] + ([InsuranceEvent(status="Pending Member")] if flagged else [])
        if flagged: r.notes = [InsuranceNote(by="System", text="Incomplete policy details — flagged for manual verification (Pending Member Confirmation).")]
        att = get_attachment(b.get("attachmentId"))
        if att: r.docs.append(att)
        db.session.add(r); db.session.flush()
        notify(g.user, "status", f"Insurance request #{rid} received", "Your policy reference looks incomplete — staff will contact you to confirm." if flagged else "A staff member will follow up on your case.",
               "/member/insurance", {"title": f"Permohonan insurans #{rid} diterima", "body": "Kakitangan kami akan membuat susulan kes anda."})
        audit("Submitted insurance request", "#" + rid); db.session.commit()
        return jsonify(r.to_dict()), 201

    @app.patch("/api/insurance/<rid>")
    @auth("staff", "admin")
    def update_insurance(rid):
        r = db.session.get(InsuranceRequest, rid)
        if not r: raise ApiError("Not found.", 404)
        b = body(); status = b.get("status")
        if status and status != r.status:
            if status not in INSURANCE_FLOW.get(r.status, []): raise ApiError(f"Invalid transition: {r.status} → {status}", 409)
            r.status = status; r.events.append(InsuranceEvent(status=status))
        if "due" in b: r.due = _parse_date(b["due"])
        if "outcome" in b: r.outcome = b["outcome"]
        r.assignee = b.get("assignee") or r.assignee or g.user.short
        if b.get("note"): r.notes.append(InsuranceNote(by=g.user.short, text=b["note"][:4000]))
        if b.get("attachmentId"): r.docs.append(get_attachment(b["attachmentId"]))
        r.updated = now()
        notify(r.member, "status", f"Insurance case #{rid} is {r.status}", b.get("note") or "Your insurance request was updated.", "/member/insurance",
               {"title": f"Kes insurans #{rid} kini {STBM.get(r.status, r.status)}", "body": b.get("note") or "Permohonan insurans anda telah dikemas kini."},
               tpl="insurance_updated", ref=f"#{rid}", status=r.status)
        audit(f"Updated insurance → {r.status}" if status else "Recorded follow-up note", "#" + rid); db.session.commit()
        return jsonify(r.to_dict())

    def _parse_date(s):
        if not s: return None
        from datetime import datetime
        return datetime.fromisoformat(s.replace("Z", "")[:19]) if "T" in s else datetime.fromisoformat(s)

    # ------------------------------------------------------------------ chatbot (UC_CHAT_01)
    @app.post("/api/chat")
    @auth("member")
    def chat():
        b = body(); text = (b.get("message") or "").strip()[:1000]
        if not text: raise ApiError("Empty message.")
        u = g.user
        today = now().date()
        comps = [{**c.to_dict(internal=False), "updated_label": c.updated.strftime("%d %b")} for c in Complaint.query.filter_by(member_id=u.id).order_by(Complaint.created.desc()).all()]
        pols = [{"product": p.product, "policyNo": p.policy_no, "renewal_label": p.renewal.strftime("%d %b %Y"), "daysLeft": (p.renewal.date() - today).days} for p in Policy.query.filter_by(member_id=u.id).all()]
        kb = [a.to_dict() for a in KBArticle.query.all()]
        r = chatbot.respond(text, user={"sector": u.sector}, complaints=comps, policies=pols, kb=kb)
        s = db.session.get(ChatSession, b.get("sessionId") or "")
        if not s or s.user_id != u.id:
            s = ChatSession(id=f"S-{alloc('chat')}", user_id=u.id, lang=r["lang"]); db.session.add(s)
        s.messages.append(ChatMessage(sender="user", text=text, lang=r["lang"]))
        s.messages.append(ChatMessage(sender="bot", text=r["text"], intent=r["intent"], conf=float(r["confidence"]), lang=r["lang"], mixed=r["mixed"], ms=r["ms"], actions=r["actions"]))
        s.intent, s.confidence, s.lang = r["intent"], float(r["confidence"]), r["lang"]
        s.outcome = "Escalated" if s.esc_status else r["outcome"]
        if r["confidence"] < chatbot.ESCALATION_THRESHOLD: s.low_conf = True
        db.session.commit()
        return jsonify({"sessionId": s.id, "reply": {k: r[k] for k in ("text", "intent", "confidence", "lang", "mixed", "actions", "outcome", "ms")}, "session": s.to_dict()})

    @app.post("/api/chat/<sid>/escalate")
    @auth("member")
    def escalate(sid):
        s = db.session.get(ChatSession, sid)
        if not s or s.user_id != g.user.id: raise ApiError("Not found.", 404)
        if not s.esc_status:
            s.esc_status, s.esc_at = "Waiting", now()
            s.esc_reason = (body().get("reason") or (f"Low confidence ({s.confidence:.2f})" if s.low_conf else "Member requested staff"))[:120]
            s.outcome = "Escalated"
            s.messages.append(ChatMessage(sender="system", text="Chat escalated to CODEX staff — a staff member will reply here."))
            for st in User.query.filter_by(role="staff", status="Active").all():
                db.session.add(Notification(user_id=st.id, kind="chat", title=f"Chat {sid} escalated", body=s.esc_reason, link="/staff/escalations"))
            audit("Escalated chat to staff", sid); db.session.commit()
        return jsonify(s.to_dict())

    @app.post("/api/chat/<sid>/staff")
    @auth("staff", "admin")
    def staff_chat(sid):
        s = db.session.get(ChatSession, sid)
        if not s or not s.esc_status: raise ApiError("Not found.", 404)
        b = body(); text = (b.get("text") or "").strip()
        if text: s.messages.append(ChatMessage(sender="staff", by=g.user.short, text=text[:2000]))
        s.esc_staff = g.user.short
        s.esc_status = "Resolved" if b.get("close") else "In Progress"
        if b.get("close"): s.messages.append(ChatMessage(sender="system", text=f"{g.user.short} closed this conversation."))
        if text:
            m = db.session.get(User, s.user_id)
            notify(m, "chat", f"{g.user.short} replied in chat", text, "/member/chatbot", {"title": f"{g.user.short} membalas dalam sembang", "body": text})
        audit("Closed escalated chat" if b.get("close") else "Replied to escalated chat", sid); db.session.commit()
        return jsonify(s.to_dict())

    @app.post("/api/chat/recognise")
    @auth("staff", "admin")
    def recognise():
        r = chatbot.recognise(body().get("text", ""))
        return jsonify({**r, "confidence": float(r["confidence"])})

    # ------------------------------------------------------------------ notifications
    @app.post("/api/notifications/<int:nid>/read")
    @auth()
    def mark_read(nid):
        n = db.session.get(Notification, nid)
        if n and n.user_id == g.user.id: n.read = True; db.session.commit()
        return jsonify({"ok": True})

    @app.post("/api/notifications/read-all")
    @auth()
    def mark_all():
        Notification.query.filter_by(user_id=g.user.id, read=False).update({"read": True}); db.session.commit()
        return jsonify({"ok": True})

    # ------------------------------------------------------------------ admin (UC_ADM_01)
    @app.post("/api/admin/categories")
    @app.put("/api/admin/categories/<int:cid>")
    @auth("admin")
    def save_category(cid=None):
        b = body(); name = (b.get("name") or "").strip()
        if not name: raise ApiError("Name is required.")
        dup = Category.query.filter(func.lower(Category.name) == name.lower(), Category.id != (cid or -1)).first()
        if dup: raise ApiError("A category with this name already exists.", 409)
        c = db.session.get(Category, cid) if cid else Category()
        if cid and not c: raise ApiError("Not found.", 404)
        old = c.name
        c.name, c.description, c.active, c.sla = name, b.get("description", ""), bool(b.get("active", True)), max(1, int(b.get("sla") or 5))
        if not cid: db.session.add(c)
        elif old != name: Complaint.query.filter_by(category=old).update({"category": name})
        audit("Edited category" if cid else "Created category", name); db.session.commit()
        return jsonify(c.to_dict())

    @app.delete("/api/admin/categories/<int:cid>")
    @auth("admin")
    def delete_category(cid):
        c = db.session.get(Category, cid)
        if not c: raise ApiError("Not found.", 404)
        if Complaint.query.filter_by(category=c.name).count():
            c.active = False; audit("Deactivated category", c.name)
        else:
            db.session.delete(c); audit("Deleted category", c.name)
        db.session.commit(); return jsonify({"ok": True})

    @app.post("/api/admin/kb")
    @app.put("/api/admin/kb/<int:aid>")
    @auth("admin")
    def save_kb(aid=None):
        b = body()
        if not all((b.get(k) or "").strip() for k in ("title", "answer_en", "answer_bm")) or b.get("intent") not in chatbot.INTENTS:
            raise ApiError("Intent, title and both answers are required.")
        a = db.session.get(KBArticle, aid) if aid else KBArticle()
        if aid and not a: raise ApiError("Not found.", 404)
        for k in ("intent", "title", "answer_en", "answer_bm"): setattr(a, k, b[k])
        a.active = bool(b.get("active", True))
        if not aid: db.session.add(a)
        audit("Edited KB article" if aid else "Created KB article", a.title); db.session.commit()
        return jsonify(a.to_dict())

    @app.delete("/api/admin/kb/<int:aid>")
    @auth("admin")
    def delete_kb(aid):
        a = db.session.get(KBArticle, aid)
        if a: audit("Deleted KB article", a.title); db.session.delete(a); db.session.commit()
        return jsonify({"ok": True})

    @app.post("/api/admin/users")
    @app.put("/api/admin/users/<uid>")
    @auth("admin")
    def save_user(uid=None):
        b = body(); name, email = (b.get("name") or "").strip(), (b.get("email") or "").strip().lower()
        if not name or not re.match(r"^\S+@\S+\.\S+$", email) or b.get("role") not in ("member", "staff", "admin"):
            raise ApiError("Name, a valid email and a role are required.")
        if User.query.filter(func.lower(User.email) == email, User.id != (uid or "")).first(): raise ApiError("Email already in use.", 409)
        if uid:
            u = db.session.get(User, uid)
            if not u: raise ApiError("Not found.", 404)
            if u.id == g.user.id and (b.get("role") != "admin" or b.get("status") != "Active"): raise ApiError("You cannot demote or deactivate your own account.")
        else:
            n = alloc("user")
            u = User(id=f"U-{n}", password_hash=seeder.hashpw(seeder.DEMO_PASSWORD)); db.session.add(u)
            if b["role"] == "member": u.member_no = f"CODEX-{300000 + n}"
            else: u.staff_no = f"Staff #{n % 1000:03d}"
        parts = name.split()
        u.name, u.email, u.role, u.status, u.phone = name, email, b["role"], b.get("status", "Active"), b.get("phone")
        u.short = u.staff_no if u.role == "staff" and u.staff_no else f"{parts[0][0]}. {parts[-1]}"
        if u.role == "member": u.sector = b.get("sector") or u.sector or "Government"
        audit("Edited user" if uid else "Created user", email); db.session.commit()
        return jsonify(u.to_dict())

    @app.post("/api/admin/users/<uid>/reset-password")
    @auth("admin")
    def reset_user_password(uid):
        u = db.session.get(User, uid)
        if not u: raise ApiError("Not found.", 404)
        temp = seeder.DEMO_PASSWORD if app.config["DEMO_MODE"] else secrets.token_urlsafe(9)
        u.password_hash = seeder.hashpw(temp); u.failed_logins = 0; u.locked_until = None
        send_email(u.email, "Your AI-CMS password was reset", f"Your temporary password is {temp}. Please change it after signing in.")
        audit("Reset password", u.email); db.session.commit()
        return jsonify({"ok": True, **({"temporary": temp} if app.config["DEMO_MODE"] else {})})

    @app.put("/api/admin/templates/<int:tid>")
    @auth("admin")
    def save_template(tid):
        t = db.session.get(NotificationTemplate, tid)
        if not t: raise ApiError("Not found.", 404)
        b = body()
        for k in ("channel", "subject", "body_en", "body_bm"):
            if k in b: setattr(t, k, b[k])
        if "active" in b: t.active = bool(b["active"])
        audit("Edited notification template", t.event); db.session.commit()
        return jsonify(t.to_dict())

    @app.put("/api/admin/settings")
    @auth("admin")
    def save_settings():
        b = body()
        for k in ("aiOutage", "otpForStaff"):
            if k in b: set_setting(k, bool(b[k])); audit(f"Changed setting {k} → {bool(b[k])}", "System settings")
        db.session.commit(); return jsonify({"ok": True})

    @app.get("/api/admin/ai/metrics")
    @auth("admin")
    def ai_metrics():
        m = classifier.model()["metrics"]
        return jsonify({"classifier": m, "chatbot": _chat_metrics(), "verifiedAvailable": Complaint.query.filter(Complaint.verified_label.isnot(None)).count()})

    @app.post("/api/admin/ai/retrain")
    @auth("admin")
    def retrain():
        extra = [{"text": f"{c.subject} {c.subject} {c.description}", "label": c.verified_label} for c in Complaint.query.filter(Complaint.verified_label.isnot(None)).all()]
        m = classifier.train(extra, version_note=f"retrained with {len(extra)} staff-verified complaints")
        db.session.add(ModelVersion(by=g.user.short, note=m["version_note"], macro_f1=m["lr"]["macroF1"], accuracy=m["lr"]["accuracy"], extra_records=len(extra), metrics=m))
        audit("Retrained AI classifier", f"F1 {m['lr']['macroF1']:.3f}"); db.session.commit()
        return jsonify(m)

    @app.get("/api/admin/export/<kind>.csv")
    @auth("admin")
    def export_csv(kind):
        buf = io.StringIO(); w = csv.writer(buf)
        if kind == "complaints":
            w.writerow(["ticket", "member", "subject", "language", "category", "ai_category", "ai_confidence", "priority", "status", "assigned", "created", "due", "resolved", "sla_met", "csat"])
            for c in Complaint.query.order_by(Complaint.created).all():
                met = "" if not c.resolved_at else ("yes" if c.resolved_at <= c.due_at else "no")
                w.writerow([c.id, c.member.short, c.subject, c.lang, c.category, c.ai_category, c.confidence, c.priority, c.status, c.assignee or "", iso(c.created), iso(c.due_at), iso(c.resolved_at), met, c.csat or ""])
        elif kind == "insurance":
            w.writerow(["reference", "member", "type", "product", "policy", "sector", "status", "flagged", "created"])
            for r in InsuranceRequest.query.order_by(InsuranceRequest.created).all():
                w.writerow([r.id, r.member.short, r.type, r.product, r.policy_ref, r.sector, r.status, r.flagged, iso(r.created)])
        elif kind == "audit":
            w.writerow(["timestamp", "user", "role", "action", "target", "ip"])
            for a in AuditLog.query.order_by(AuditLog.at).all():
                w.writerow([iso(a.at), a.user, a.role, a.action, a.target, a.ip or ""])
        else:
            raise ApiError("Unknown export.", 404)
        return Response(buf.getvalue(), mimetype="text/csv", headers={"Content-Disposition": f'attachment; filename="aicms-{kind}.csv"'})

    def _reseed(demo):
        keep = [s.to_dict() for s in StudySession.query.all()]
        who = (g.user.short, g.user.role) if getattr(g, "user", None) else ("System", "admin")
        db.session.commit(); db.session.close()  # release locks before dropping tables
        db.drop_all(); db.create_all(); seeder.seed_all(demo=demo)
        db.session.add(AuditLog(user=who[0], role="Admin", action="Reset demo data (study results kept)" if demo else "Started with empty data (study results kept)",
                                target="System", ip=request.headers.get("X-Forwarded-For", request.remote_addr)))
        for s in keep:
            db.session.add(StudySession(code=s["code"], profile={k: s.get(k) for k in ("age", "gender", "education", "occupation", "literacy", "consent", "language")},
                                        tasks=s["tasks"], sus=s["sus"], sus_score=s["susScore"], comments=s["comments"], ui_lang=s["uiLang"], device=s["device"], finished=now()))
        db.session.commit(); return jsonify({"ok": True})

    @app.post("/api/admin/reset-demo")
    @auth("admin")
    def reset_demo():
        return _reseed(True)

    @app.post("/api/admin/start-empty")
    @auth("admin")
    def start_empty():
        return _reseed(False)

    # ------------------------------------------------------------------ usability study
    @app.post("/api/study/start")
    def study_start():
        b = body(); p = b.get("profile") or {}
        if not p.get("consent"): raise ApiError("Consent is required.")
        n = StudySession.query.count() + 1
        code = (b.get("code") or f"P{n:02d}").strip()[:20]
        u, ticket = seeder.seed_study_member(code)
        s = StudySession(code=code, user_id=u.id, profile=p, device=request.headers.get("User-Agent", "")[:200])
        db.session.add(s); db.session.commit()
        return jsonify({"studyId": s.id, "code": code, "ticket": ticket, **_session_for(u)})

    @app.post("/api/study/<int:sid>/finish")
    def study_finish(sid):
        s = db.session.get(StudySession, sid); b = body()
        if not s or s.finished: raise ApiError("Study session not found.", 404)
        sus = b.get("sus") or []
        if len(sus) != 10 or not all(isinstance(v, int) and 1 <= v <= 5 for v in sus): raise ApiError("All 10 SUS answers (1–5) are required.")
        s.sus, s.tasks, s.comments, s.ui_lang, s.finished = sus, b.get("tasks") or [], (b.get("comments") or "")[:2000], b.get("uiLang"), now()
        s.sus_score = sum((v - 1) if i % 2 == 0 else (5 - v) for i, v in enumerate(sus)) * 2.5
        db.session.commit()
        return jsonify(s.to_dict())

    @app.delete("/api/study/<int:sid>")
    @auth("staff", "admin")
    def study_delete(sid):
        s = db.session.get(StudySession, sid)
        if s: db.session.delete(s); audit("Deleted study session", s.code); db.session.commit()
        return jsonify({"ok": True})

    # ------------------------------------------------------------------ public (landing page)
    @app.get("/api/public/stats")
    def public_stats():
        resolved = Complaint.query.filter(Complaint.resolved_at.isnot(None)).all()
        hrs = [(c.resolved_at - c.created).total_seconds() / 3600 for c in resolved]
        cs = [c.csat for c in resolved if c.csat]
        return jsonify({"complaints": Complaint.query.count(), "avgResolutionHours": round(sum(hrs) / len(hrs), 1) if hrs else None,
                        "csat": round(sum(cs) / len(cs), 2) if cs else None, "members": User.query.filter_by(role="member", is_study=False).count()})

    @app.get("/api/health")
    def health():
        db.session.execute(db.text("select 1"))
        return jsonify({"ok": True, "db": app.config["SQLALCHEMY_DATABASE_URI"].split(":")[0], "model": classifier.model()["metrics"]["trained_at"]})

    # ------------------------------------------------------------------ SPA
    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.errorhandler(404)
    def spa(e):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Not found."}), 404
        p = os.path.join(app.static_folder, "index.html")
        return (send_from_directory(app.static_folder, "index.html"), 200) if os.path.exists(p) else ("Front-end not built", 404)

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        if request.path.startswith("/api/"): resp.headers["Cache-Control"] = "no-store"
        return resp

    return app


_chat_cache = {}


def _chat_metrics():
    if "m" not in _chat_cache:
        _chat_cache["m"] = chatbot.evaluate_chatbot()
    return _chat_cache["m"]


def _bootstrap_model():
    """Load the newest retrained model (if any) so restarts keep improvements; else train the baseline."""
    latest = ModelVersion.query.order_by(ModelVersion.id.desc()).first()
    if latest and latest.extra_records:
        extra = [{"text": f"{c.subject} {c.subject} {c.description}", "label": c.verified_label} for c in Complaint.query.filter(Complaint.verified_label.isnot(None)).all()]
        classifier.train(extra, version_note=latest.note)
    else:
        m = classifier.train()
        if not latest:
            db.session.add(ModelVersion(by="System", note="baseline (synthetic dataset)", macro_f1=m["lr"]["macroF1"], accuracy=m["lr"]["accuracy"], extra_records=0, metrics=m))
            db.session.commit()
    chatbot.build_index()
