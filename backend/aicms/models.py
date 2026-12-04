"""AI-CMS relational data model (SRS §3.6 Logical Database Requirements). Runs on PostgreSQL (production) or SQLite (local dev)."""
from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
now = lambda: datetime.now(timezone.utc).replace(tzinfo=None)


def iso(d):
    return d.isoformat(timespec="seconds") + "Z" if d else None


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.String(16), primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    short = db.Column(db.String(40), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(10), nullable=False)  # member | staff | admin
    status = db.Column(db.String(10), default="Active")
    member_no = db.Column(db.String(20))
    staff_no = db.Column(db.String(20))
    phone = db.Column(db.String(30))
    sector = db.Column(db.String(20))
    pref_lang = db.Column(db.String(20), default="English")
    notif_pref = db.Column(db.String(30), default="Email + In-app")
    joined = db.Column(db.DateTime, default=now)
    failed_logins = db.Column(db.Integer, default=0)
    locked_until = db.Column(db.DateTime)
    is_study = db.Column(db.Boolean, default=False)

    def to_dict(self, full=True):
        d = {"id": self.id, "name": self.name, "short": self.short, "email": self.email, "role": self.role, "status": self.status,
             "memberNo": self.member_no, "staffNo": self.staff_no}
        if full:
            d.update({"phone": self.phone, "sector": self.sector, "prefLang": self.pref_lang, "notifPref": self.notif_pref, "joined": iso(self.joined)})
        return d


class Category(db.Model):
    __tablename__ = "categories"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), unique=True, nullable=False)
    description = db.Column(db.String(200), default="")
    active = db.Column(db.Boolean, default=True)
    sla = db.Column(db.Integer, default=5)  # target resolution in days

    def to_dict(self):
        return {"id": self.id, "name": self.name, "description": self.description, "active": self.active, "sla": self.sla}


class Attachment(db.Model):
    __tablename__ = "attachments"
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.String(16), db.ForeignKey("users.id"))
    filename = db.Column(db.String(200))
    mime = db.Column(db.String(80))
    size = db.Column(db.Integer)
    data = db.Column(db.LargeBinary)  # stored in the database so it survives redeploys on ephemeral disks
    created = db.Column(db.DateTime, default=now)

    def to_dict(self):
        return {"id": self.id, "name": self.filename, "size": self.size, "type": self.mime, "url": f"/api/uploads/{self.id}"}


class Complaint(db.Model):
    __tablename__ = "complaints"
    id = db.Column(db.String(16), primary_key=True)
    member_id = db.Column(db.String(16), db.ForeignKey("users.id"), index=True)
    subject = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    lang = db.Column(db.String(4), default="en")
    category = db.Column(db.String(60))
    ai_category = db.Column(db.String(60))
    confidence = db.Column(db.Float, default=0)
    ai_available = db.Column(db.Boolean, default=True)
    scores = db.Column(db.JSON)
    ai_ms = db.Column(db.Float)
    routing = db.Column(db.String(60))
    priority = db.Column(db.String(10), default="Normal")
    status = db.Column(db.String(20), default="New", index=True)
    assignee = db.Column(db.String(40))
    manual_triage = db.Column(db.Boolean, default=False)
    overridden = db.Column(db.Boolean, default=False)
    verified_label = db.Column(db.String(60))  # staff-confirmed category → used for AI retraining
    attachment_id = db.Column(db.Integer, db.ForeignKey("attachments.id"))
    due_at = db.Column(db.DateTime)
    resolved_at = db.Column(db.DateTime)
    csat = db.Column(db.Integer)
    csat_comment = db.Column(db.String(500))
    created = db.Column(db.DateTime, default=now, index=True)
    updated = db.Column(db.DateTime, default=now)
    member = db.relationship("User")
    attachment = db.relationship("Attachment")
    events = db.relationship("ComplaintEvent", order_by="ComplaintEvent.id", cascade="all, delete-orphan")
    messages = db.relationship("ComplaintMessage", order_by="ComplaintMessage.id", cascade="all, delete-orphan")

    def to_dict(self, internal=True):
        return {
            "id": self.id, "memberId": self.member_id, "memberName": self.member.short if self.member else "", "subject": self.subject,
            "description": self.description, "lang": self.lang, "category": self.category, "aiCategory": self.ai_category,
            "confidence": self.confidence, "aiAvailable": self.ai_available, "scores": self.scores or [], "aiMs": self.ai_ms,
            "routing": self.routing, "priority": self.priority, "status": self.status, "assignee": self.assignee,
            "manualTriage": self.manual_triage, "overridden": self.overridden, "verified": bool(self.verified_label),
            "attachment": self.attachment.to_dict() if self.attachment else None,
            "dueAt": iso(self.due_at), "resolvedAt": iso(self.resolved_at), "csat": self.csat, "csatComment": self.csat_comment,
            "created": iso(self.created), "updated": iso(self.updated),
            "history": [{"status": e.status, "at": iso(e.at), "by": e.by} for e in self.events],
            "responses": [m.to_dict() for m in self.messages if internal or not m.internal],
        }


class ComplaintEvent(db.Model):
    __tablename__ = "complaint_events"
    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(db.String(16), db.ForeignKey("complaints.id"), index=True)
    status = db.Column(db.String(20))
    by = db.Column(db.String(40))
    at = db.Column(db.DateTime, default=now)


class ComplaintMessage(db.Model):
    __tablename__ = "complaint_messages"
    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(db.String(16), db.ForeignKey("complaints.id"), index=True)
    by = db.Column(db.String(40))
    role = db.Column(db.String(10))
    internal = db.Column(db.Boolean, default=False)
    text = db.Column(db.Text)
    at = db.Column(db.DateTime, default=now)

    def to_dict(self):
        return {"by": self.by, "role": self.role, "internal": self.internal, "text": self.text, "at": iso(self.at)}


class Policy(db.Model):
    __tablename__ = "policies"
    id = db.Column(db.Integer, primary_key=True)
    member_id = db.Column(db.String(16), db.ForeignKey("users.id"), index=True)
    product = db.Column(db.String(40))
    policy_no = db.Column(db.String(20))
    renewal = db.Column(db.DateTime)
    premium = db.Column(db.String(40))

    def to_dict(self):
        return {"id": self.id, "memberId": self.member_id, "product": self.product, "policyNo": self.policy_no, "renewal": iso(self.renewal), "premium": self.premium}


class InsuranceRequest(db.Model):
    __tablename__ = "insurance_requests"
    id = db.Column(db.String(16), primary_key=True)
    member_id = db.Column(db.String(16), db.ForeignKey("users.id"), index=True)
    type = db.Column(db.String(20))
    product = db.Column(db.String(40))
    policy_ref = db.Column(db.String(20))
    sector = db.Column(db.String(20))
    details = db.Column(db.Text)
    contact = db.Column(db.String(20), default="Email")
    status = db.Column(db.String(20), default="New", index=True)
    due = db.Column(db.DateTime)
    outcome = db.Column(db.String(60), default="")
    assignee = db.Column(db.String(40))
    flagged = db.Column(db.Boolean, default=False)
    created = db.Column(db.DateTime, default=now)
    updated = db.Column(db.DateTime, default=now)
    member = db.relationship("User")
    notes = db.relationship("InsuranceNote", order_by="InsuranceNote.id", cascade="all, delete-orphan")
    events = db.relationship("InsuranceEvent", order_by="InsuranceEvent.id", cascade="all, delete-orphan")
    docs = db.relationship("Attachment", secondary="insurance_docs")

    def to_dict(self):
        return {"id": self.id, "memberId": self.member_id, "memberName": self.member.short if self.member else "", "type": self.type,
                "product": self.product, "policyRef": self.policy_ref or "", "sector": self.sector, "details": self.details,
                "contact": self.contact, "status": self.status, "due": iso(self.due), "outcome": self.outcome, "assignee": self.assignee,
                "flagged": self.flagged, "created": iso(self.created), "updated": iso(self.updated),
                "notes": [{"by": n.by, "at": iso(n.at), "text": n.text} for n in self.notes],
                "history": [{"status": e.status, "at": iso(e.at)} for e in self.events], "docs": [d.to_dict() for d in self.docs]}


insurance_docs = db.Table("insurance_docs", db.Column("request_id", db.String(16), db.ForeignKey("insurance_requests.id")),
                          db.Column("attachment_id", db.Integer, db.ForeignKey("attachments.id")))


class InsuranceNote(db.Model):
    __tablename__ = "insurance_notes"
    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.String(16), db.ForeignKey("insurance_requests.id"), index=True)
    by = db.Column(db.String(40))
    text = db.Column(db.Text)
    at = db.Column(db.DateTime, default=now)


class InsuranceEvent(db.Model):
    __tablename__ = "insurance_events"
    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.String(16), db.ForeignKey("insurance_requests.id"), index=True)
    status = db.Column(db.String(20))
    at = db.Column(db.DateTime, default=now)


class KBArticle(db.Model):
    __tablename__ = "kb_articles"
    id = db.Column(db.Integer, primary_key=True)
    intent = db.Column(db.String(40))
    title = db.Column(db.String(120))
    answer_en = db.Column(db.Text)
    answer_bm = db.Column(db.Text)
    active = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {"id": self.id, "intent": self.intent, "title": self.title, "answer_en": self.answer_en, "answer_bm": self.answer_bm, "active": self.active}


class NotificationTemplate(db.Model):
    __tablename__ = "notification_templates"
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(30), unique=True)
    event = db.Column(db.String(60))
    channel = db.Column(db.String(30))
    subject = db.Column(db.String(160))
    body_en = db.Column(db.Text)
    body_bm = db.Column(db.Text)
    active = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {"id": self.id, "key": self.key, "event": self.event, "channel": self.channel, "subject": self.subject,
                "body_en": self.body_en, "body_bm": self.body_bm, "active": self.active}


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(16), db.ForeignKey("users.id"), index=True)
    kind = db.Column(db.String(12))
    title = db.Column(db.String(200))
    body = db.Column(db.Text)
    title_bm = db.Column(db.String(200))
    body_bm = db.Column(db.Text)
    link = db.Column(db.String(120))
    read = db.Column(db.Boolean, default=False)
    at = db.Column(db.DateTime, default=now)

    def to_dict(self):
        return {"id": self.id, "userId": self.user_id, "kind": self.kind, "title": self.title, "body": self.body,
                "bm": {"title": self.title_bm, "body": self.body_bm} if self.title_bm else None, "link": self.link, "read": self.read, "at": iso(self.at)}


class OutboxEmail(db.Model):
    """Every e-mail the system sends (SMTP when configured; otherwise recorded here only)."""
    __tablename__ = "outbox"
    id = db.Column(db.Integer, primary_key=True)
    to = db.Column(db.String(160))
    subject = db.Column(db.String(200))
    body = db.Column(db.Text)
    status = db.Column(db.String(12), default="queued")  # sent | simulated | failed
    at = db.Column(db.DateTime, default=now)

    def to_dict(self):
        return {"id": self.id, "to": self.to, "subject": self.subject, "body": self.body, "status": self.status, "at": iso(self.at)}


class ChatSession(db.Model):
    __tablename__ = "chat_sessions"
    id = db.Column(db.String(16), primary_key=True)
    user_id = db.Column(db.String(16), db.ForeignKey("users.id"), index=True)
    lang = db.Column(db.String(4))
    intent = db.Column(db.String(40))
    confidence = db.Column(db.Float)
    outcome = db.Column(db.String(12))
    low_conf = db.Column(db.Boolean, default=False)
    esc_status = db.Column(db.String(12))
    esc_staff = db.Column(db.String(40))
    esc_at = db.Column(db.DateTime)
    esc_reason = db.Column(db.String(120))
    started = db.Column(db.DateTime, default=now)
    messages = db.relationship("ChatMessage", order_by="ChatMessage.id", cascade="all, delete-orphan")

    def to_dict(self):
        return {"id": self.id, "userId": self.user_id, "lang": self.lang, "intent": self.intent, "confidence": self.confidence,
                "outcome": self.outcome, "lowConf": self.low_conf, "started": iso(self.started),
                "escalation": {"status": self.esc_status, "staff": self.esc_staff, "at": iso(self.esc_at), "reason": self.esc_reason} if self.esc_status else None,
                "messages": [m.to_dict() for m in self.messages]}


class ChatMessage(db.Model):
    __tablename__ = "chat_messages"
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(16), db.ForeignKey("chat_sessions.id"), index=True)
    sender = db.Column(db.String(8))  # user | bot | staff | system
    by = db.Column(db.String(40))
    text = db.Column(db.Text)
    intent = db.Column(db.String(40))
    conf = db.Column(db.Float)
    lang = db.Column(db.String(4))
    mixed = db.Column(db.Boolean)
    ms = db.Column(db.Float)
    actions = db.Column(db.JSON)
    at = db.Column(db.DateTime, default=now)

    def to_dict(self):
        d = {"from": self.sender, "text": self.text, "at": iso(self.at)}
        if self.sender == "bot":
            d.update({"intent": self.intent, "conf": self.conf, "lang": self.lang, "mixed": self.mixed, "ms": self.ms, "actions": self.actions or []})
        if self.by:
            d["by"] = self.by
        return d


class AuditLog(db.Model):
    __tablename__ = "audit_log"
    id = db.Column(db.Integer, primary_key=True)
    at = db.Column(db.DateTime, default=now, index=True)
    user = db.Column(db.String(60))
    role = db.Column(db.String(10))
    action = db.Column(db.String(120))
    target = db.Column(db.String(120))
    ip = db.Column(db.String(45))

    def to_dict(self):
        return {"id": self.id, "at": iso(self.at), "user": self.user, "role": self.role, "action": self.action, "target": self.target}


class Setting(db.Model):
    __tablename__ = "settings"
    key = db.Column(db.String(40), primary_key=True)
    value = db.Column(db.JSON)


class OtpChallenge(db.Model):
    __tablename__ = "otp_challenges"
    id = db.Column(db.String(32), primary_key=True)
    user_id = db.Column(db.String(16), db.ForeignKey("users.id"))
    code_hash = db.Column(db.String(100))
    expires = db.Column(db.DateTime)
    attempts = db.Column(db.Integer, default=0)


class ModelVersion(db.Model):
    __tablename__ = "model_versions"
    id = db.Column(db.Integer, primary_key=True)
    at = db.Column(db.DateTime, default=now)
    by = db.Column(db.String(40))
    note = db.Column(db.String(120))
    macro_f1 = db.Column(db.Float)
    accuracy = db.Column(db.Float)
    extra_records = db.Column(db.Integer)
    metrics = db.Column(db.JSON)

    def to_dict(self):
        return {"id": self.id, "at": iso(self.at), "by": self.by, "note": self.note, "macroF1": self.macro_f1, "accuracy": self.accuracy, "extra": self.extra_records}


class StudySession(db.Model):
    __tablename__ = "study_sessions"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20))
    user_id = db.Column(db.String(16))
    profile = db.Column(db.JSON)
    tasks = db.Column(db.JSON)
    sus = db.Column(db.JSON)
    sus_score = db.Column(db.Float)
    comments = db.Column(db.Text)
    ui_lang = db.Column(db.String(4))
    device = db.Column(db.String(200))
    started = db.Column(db.DateTime, default=now)
    finished = db.Column(db.DateTime)

    def to_dict(self):
        p = self.profile or {}
        return {"id": self.id, "code": self.code, **p, "tasks": self.tasks or [], "sus": self.sus or [], "susScore": self.sus_score,
                "comments": self.comments, "uiLang": self.ui_lang, "device": self.device, "date": iso(self.finished or self.started)}
