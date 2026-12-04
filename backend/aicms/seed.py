"""Demo seed data (mirrors the Figma wireframes). Dates are relative to 'now' so reminders stay realistic."""
from datetime import timedelta
import bcrypt
from .models import (db, now, User, Category, Complaint, ComplaintEvent, ComplaintMessage, Policy, InsuranceRequest, InsuranceNote,
                     InsuranceEvent, KBArticle, NotificationTemplate, Notification, ChatSession, ChatMessage, AuditLog, Setting)
from .ai.classifier import ROUTING

DEMO_PASSWORD = "demo123"


def ago(days, h=10, m=0):
    d = now() - timedelta(days=days)
    d = d.replace(hour=h, minute=m, second=0, microsecond=0)
    return min(d, now() - timedelta(minutes=20 + (23 - h if days == 0 else 0)))


def ahead(days):
    return (now() + timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)


def hashpw(pw):
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=10)).decode()


USERS = [
    ("U-1001", "Shehabuldin Ahmed Alashhab", "S. Ahmed", "s.ahmed@codex.my", "member", "Active", "CODEX-297124", None, "+60 12-345 6789", "Government", 320),
    ("U-1002", "Karim Abdullah", "A. Karim", "karim@codex.my", "member", "Inactive", "CODEX-288410", None, "+60 13-220 1189", "Private", 540),
    ("U-1003", "Siew Lee", "S. Lee", "siew.lee@gmail.com", "member", "Active", "CODEX-291002", None, "+60 16-771 2034", "Private", 430),
    ("U-1004", "Nur Husna Rahim", "N. Husna", "n.husna@gmail.com", "member", "Active", "CODEX-276554", None, "+60 19-404 8822", "Government", 750),
    ("U-1005", "Richard Tan", "R. Tan", "r.tan@yahoo.com", "member", "Active", "CODEX-283119", None, "+60 12-981 3300", "Self-employed", 660),
    ("U-1006", "Mohd Faiz Ismail", "M. Faiz", "m.faiz@gmail.com", "member", "Active", "CODEX-290877", None, "+60 17-550 1290", "Government", 365),
    ("U-1007", "Linda Wong", "L. Wong", "l.wong@gmail.com", "member", "Active", "CODEX-279340", None, "+60 11-2345 6701", "Private", 830),
    ("U-1008", "Zainab Aminah", "Z. Aminah", "z.aminah@gmail.com", "member", "Active", "CODEX-285561", None, "+60 14-887 2210", "Government", 580),
    ("U-1009", "Kavitha Devi", "K. Devi", "k.devi@gmail.com", "member", "Active", "CODEX-282245", None, "+60 16-332 9081", "Self-employed", 620),
    ("U-2042", "Nor Husna", "Staff #042", "husna@codex.my", "staff", "Active", None, "Staff #042", "+60 4-733 1042", None, 1400),
    ("U-2017", "Lee Wong", "Staff #017", "lee.w@codex.my", "staff", "Active", None, "Staff #017", "+60 4-733 1017", None, 1600),
    ("U-3001", "Dr. Rushdi Idrus", "Dr. Rushdi", "rushdi@codex.my", "admin", "Active", None, "Admin #001", "+60 4-733 1000", None, 1800),
]
CATEGORIES = [("Payment / Premium", "Billing, overcharge, premium issues", 3), ("Service Delay", "Slow response or processing", 5),
              ("Technical Issue", "App, login, system errors", 2), ("Insurance / Takaful", "Etiqa product enquiries", 5),
              ("General Enquiries", "Uncategorised questions", 7)]
SLA = {c[0]: c[2] for c in CATEGORIES}

KB = [
    ("check_complaint_status", "How to track a complaint",
     "To track your complaint, go to Track Complaint in the menu or tell me your ticket ID (e.g. CMP-1039). You will also get a notification whenever the status changes.",
     "Untuk menjejak aduan anda, pergi ke menu Jejak Aduan atau berikan nombor tiket anda (cth. CMP-1039). Anda juga akan menerima notifikasi setiap kali status berubah."),
    ("ask_renewal_date", "When is my policy due",
     "You receive automatic reminders 30, 14 and 3 days before your Etiqa renewal date. You can start a renewal request from Insurance & Renewals.",
     "Anda akan menerima peringatan automatik 30, 14 dan 3 hari sebelum tarikh pembaharuan Etiqa. Anda boleh mulakan permohonan pembaharuan di Insurans & Pembaharuan."),
    ("ask_discount_eligibility", "Sector discount guide",
     "CODEX members get sector-based discounts on eligible Etiqa products: Government 15%, Private sector 10%, Self-employed 5%. Final pricing is confirmed by Etiqa.",
     "Ahli CODEX menerima diskaun mengikut sektor untuk produk Etiqa yang layak: Kerajaan 15%, Swasta 10%, Bekerja sendiri 5%. Harga akhir disahkan oleh Etiqa."),
    ("submit_insurance_enquiry", "Submitting an enquiry",
     "You can submit an Etiqa enquiry, renewal or claim follow-up using the insurance form. Have your policy number ready (e.g. ETQ-2025-00231) — it takes about 2 minutes.",
     "Anda boleh hantar pertanyaan, pembaharuan atau susulan tuntutan Etiqa melalui borang insurans. Sediakan nombor polisi anda (cth. ETQ-2025-00231) — hanya kira-kira 2 minit."),
    ("escalate_to_staff", "Talking to a human agent",
     "I can connect you to a CODEX staff member. They are available Mon–Fri, 8:30am–5:00pm and will reply in this chat or by email.",
     "Saya boleh hubungkan anda dengan kakitangan CODEX. Mereka bertugas Isnin–Jumaat, 8:30 pagi–5:00 petang dan akan membalas dalam sembang ini atau melalui emel."),
    ("greeting_general", "Greetings & small talk",
     "Hello! I'm the AI-CMS Assistant. I can check your complaint status, renewal dates, sector discounts, or help you start an insurance enquiry — in English or Bahasa Malaysia.",
     "Helo! Saya Pembantu AI-CMS. Saya boleh semak status aduan, tarikh pembaharuan, diskaun sektor, atau bantu anda mulakan pertanyaan insurans — dalam Bahasa Malaysia atau Inggeris."),
]
TEMPLATES = [
    ("status_changed", "Complaint status changed", "Email + In-app", True, "Your complaint {ticket} is now {status}",
     "Dear {name}, your complaint {ticket} has been updated to \"{status}\". Log in to AI-CMS to view details.",
     "Tuan/Puan {name}, aduan {ticket} anda telah dikemas kini kepada \"{status}\". Log masuk ke AI-CMS untuk butiran."),
    ("complaint_received", "Complaint received", "Email + In-app", True, "Complaint {ticket} received",
     "Thank you {name}. We have received your complaint {ticket} and will respond within the service timeline.",
     "Terima kasih {name}. Aduan {ticket} anda telah diterima dan akan dijawab dalam tempoh perkhidmatan."),
    ("renewal_reminder", "Policy renewal reminder", "Email + SMS", True, "Your {product} renews in {days} days",
     "Reminder: your Etiqa {product} policy {policy} renews on {date}. Renew early to stay covered.",
     "Peringatan: polisi Etiqa {product} {policy} anda akan diperbaharui pada {date}. Perbaharui awal untuk kekal dilindungi."),
    ("insurance_updated", "Insurance case updated", "Email + In-app", True, "Update on insurance case {ref}",
     "Dear {name}, your insurance request {ref} is now \"{status}\".", "Tuan/Puan {name}, permohonan insurans {ref} anda kini \"{status}\"."),
    ("chat_escalated", "Chat escalated to staff", "In-app", True, "A staff member will join your chat",
     "Your chat has been passed to CODEX staff. You will be notified when they reply.", "Sembang anda telah diserahkan kepada kakitangan CODEX. Anda akan dimaklumkan apabila mereka membalas."),
    ("otp", "Login verification code (OTP)", "Email", True, "Your AI-CMS verification code",
     "Your AI-CMS verification code is {code}. It expires in 5 minutes.", "Kod pengesahan AI-CMS anda ialah {code}. Tamat dalam 5 minit."),
    ("password_reset", "Password reset", "Email", True, "Reset your AI-CMS password",
     "Use this link to reset your password. The link expires in 30 minutes: {link}", "Gunakan pautan ini untuk menetapkan semula kata laluan. Pautan tamat dalam 30 minit: {link}"),
]


def C(cid, mid, subject, desc, cat, conf, prio, status, assignee, created, hist=(), msgs=(), lang="en", csat=None, csat_comment=None):
    c = Complaint(id=cid, member_id=mid, subject=subject, description=desc, lang=lang, category=cat, ai_category=cat, confidence=conf, priority=prio,
                  status=status, assignee=assignee, manual_triage=conf < 0.6, routing=ROUTING[cat], created=created,
                  due_at=created + timedelta(days=SLA[cat]), csat=csat, csat_comment=csat_comment)
    evs = [("New", created)] + list(hist)
    c.events = [ComplaintEvent(status=s, at=a, by="System" if s == "New" else assignee) for s, a in evs]
    c.updated = evs[-1][1]
    if status in ("Resolved", "Closed"):
        c.resolved_at = next(a for s, a in evs if s == "Resolved")
        c.verified_label = cat  # historical cases: category confirmed by staff at resolution
    c.messages = [ComplaintMessage(by=b, role=r, internal=i, text=t, at=a) for b, r, i, t, a in msgs]
    return c


def seed_all(demo=True):
    """demo=True: full sample data. demo=False: a clean, empty system (accounts, categories, knowledge base, templates and the main member's policies only)."""
    pw = hashpw(DEMO_PASSWORD)
    for uid, name, short, email, role, status, mno, sno, phone, sector, joined_days in USERS:
        db.session.add(User(id=uid, name=name, short=short, email=email, password_hash=pw, role=role, status=status, member_no=mno, staff_no=sno,
                            phone=phone, sector=sector, joined=now() - timedelta(days=joined_days), pref_lang="Bahasa Malaysia" if uid == "U-1001" else "English"))
    for n, d, s in CATEGORIES:
        db.session.add(Category(name=n, description=d, sla=s))
    for intent, title, en, bm in KB:
        db.session.add(KBArticle(intent=intent, title=title, answer_en=en, answer_bm=bm))
    for key, ev, ch, act, sub, en, bm in TEMPLATES:
        db.session.add(NotificationTemplate(key=key, event=ev, channel=ch, active=act, subject=sub, body_en=en, body_bm=bm))
    db.session.flush()
    if not demo:
        _seed_empty(); return

    cs = [
        C("CMP-1043", "U-1001", "Premium overcharge query", "My monthly premium deduction this month was RM45 higher than usual. Please explain the extra charge.", "Payment / Premium", 0.82, "High", "New", None, ago(0, 14, 32)),
        C("CMP-1042", "U-1001", "Late premium payment notice", "I received a late payment notice although my premium was deducted on time from salary.", "Payment / Premium", 0.77, "High", "Assigned", "Staff #042", ago(3, 9, 12), [("Assigned", ago(3, 11))]),
        C("CMP-1039", "U-1001", "Unable to update contact number", "I am unable to change my registered phone number in the profile page. The save button returns an error each time.", "Technical Issue", 0.61, "Urgent", "In Progress", "Staff #042", ago(6, 10, 4),
          [("Assigned", ago(5, 9)), ("In Progress", ago(4, 15))],
          [("Staff #042", "staff", False, "Thanks for reporting. We are reviewing the profile update error.", ago(5, 9, 30)),
           ("Staff #042", "staff", False, "A fix is being tested. We'll confirm once resolved.", ago(4, 15, 10)),
           ("Staff #042", "staff", True, "IT ticket #IT-552 raised — validation bug on phone field (+60 format).", ago(4, 15, 12))]),
        C("CMP-1038", "U-1003", "Cannot log in to member portal", "OTP code never arrives so I cannot access my account since yesterday.", "Technical Issue", 0.91, "High", "Assigned", "Staff #042", ago(7, 16, 40), [("Assigned", ago(6, 9))]),
        C("CMP-1021", "U-1004", "Delayed claim response", "Submitted my documents three weeks ago and still no response from the counter.", "Service Delay", 0.88, "High", "Resolved", "Staff #017", ago(30, 11),
          [("Assigned", ago(29)), ("In Progress", ago(27)), ("Resolved", ago(26))],
          [("Staff #017", "staff", False, "Your documents were processed and the claim update has been sent to Etiqa. Apologies for the delay.", ago(26))], csat=4, csat_comment="Solved, but took a while."),
        C("CMP-1017", "U-1002", "Charged twice for premium", "I was charged RM120 twice for my monthly motor takaful premium.", "Payment / Premium", 0.93, "High", "Assigned", "Staff #042", ago(2, 15, 2), [("Assigned", ago(2, 16))]),
        C("CMP-0998", "U-1005", "General enquiry on coverage", "Can my family members join the cooperative and share the same takaful coverage?", "General Enquiries", 0.55, "Low", "Pending Member", "Staff #017", ago(40),
          [("Assigned", ago(39)), ("In Progress", ago(38)), ("Pending Member", ago(35))],
          [("Staff #017", "staff", False, "Could you confirm which family members (spouse/children) you wish to add?", ago(35))]),
        C("CMP-0975", "U-1009", "App login issue", "The mobile app keeps crashing when I open it.", "Technical Issue", 0.91, "Normal", "Closed", "Staff #042", ago(58),
          [("Assigned", ago(57)), ("In Progress", ago(56)), ("Resolved", ago(57, 16)), ("Closed", ago(50))], csat=5, csat_comment="Very fast, thank you!"),
        C("CMP-0968", "U-1001", "Dividend statement request", "How do I get a copy of my dividend statement for last year?", "General Enquiries", 0.84, "Low", "Closed", "Staff #017", ago(75),
          [("Assigned", ago(74)), ("In Progress", ago(73)), ("Resolved", ago(71)), ("Closed", ago(70))]),
        C("CMP-1040", "U-1007", "Bayaran balik belum diterima", "Bayaran balik RM87.50 untuk potongan berganda belum dikreditkan ke akaun saya.", "Payment / Premium", 0.86, "High", "New", None, ago(1, 9, 45), lang="bm"),
        C("CMP-1041", "U-1006", "Menunggu maklum balas", "Saya hantar dokumen dua minggu lepas dan masih tiada maklum balas.", "Service Delay", 0.58, "Normal", "New", None, ago(1, 13, 5), lang="bm"),
        C("CMP-1030", "U-1008", "Statement download error", "Error message appears when I try to download my statement.", "Technical Issue", 0.89, "Normal", "Resolved", "Staff #042", ago(18),
          [("Assigned", ago(18, 14)), ("In Progress", ago(17)), ("Resolved", ago(15))], csat=3, csat_comment="Fixed but I had to follow up twice."),
        C("CMP-1025", "U-1006", "Slow counter service", "Long waiting time and slow response at the branch counter.", "Service Delay", 0.92, "Normal", "Closed", "Staff #017", ago(24),
          [("Assigned", ago(24, 12)), ("In Progress", ago(23)), ("Resolved", ago(22)), ("Closed", ago(20))], csat=5),
    ]
    db.session.add_all(cs)

    pols = [("U-1001", "Motor Takaful", "ETQ-2025-00231", 12, "RM 1,184.00"), ("U-1001", "Medical & Health", "ETQ-2024-01190", 143, "RM 98.00 / month"),
            ("U-1006", "Motor Takaful", "ETQ-2025-00410", 5, "RM 210.00"), ("U-1007", "Family Takaful", "ETQ-2024-00781", 9, "RM 150.00 / month"),
            ("U-1008", "General / Property", "ETQ-2023-04412", 14, "RM 320.00")]
    for mid, prod, no, d, prem in pols:
        db.session.add(Policy(member_id=mid, product=prod, policy_no=no, renewal=ahead(d), premium=prem))

    def I(iid, mid, typ, prod, ref, sector, details, status, created, due=None, assignee=None, outcome="", hist=(), notes=()):
        r = InsuranceRequest(id=iid, member_id=mid, type=typ, product=prod, policy_ref=ref, sector=sector, details=details, status=status, created=created,
                             due=due, assignee=assignee, outcome=outcome, flagged=not ref)
        evs = [("New", created)] + list(hist)
        r.events = [InsuranceEvent(status=s, at=a) for s, a in evs]
        r.notes = [InsuranceNote(by=b, text=t, at=a) for b, t, a in notes]
        r.updated = evs[-1][1]
        return r
    db.session.add_all([
        I("INS-0312", "U-1001", "Renewal", "Motor Takaful", "ETQ-2025-00231", "Government", "Please renew my motor takaful for Perodua Myvi (KDK 2231). Same coverage as last year.", "New", ago(0, 11, 20), ahead(12)),
        I("INS-0299", "U-1001", "Enquiry", "Medical & Health", "ETQ-2024-01190", "Government", "What is the annual limit for outpatient treatment under my medical plan?", "In Progress", ago(5), ahead(9), "Staff #017",
          hist=[("In Progress", ago(4))], notes=[("Staff #017", "Checking plan schedule with Etiqa agent.", ago(4))]),
        I("INS-0287", "U-1007", "Claim follow-up", "Family Takaful", "ETQ-2024-00781", "Private", "Member requests an update on the status of a submitted claim. Policy reference present but supporting documents are incomplete.", "Pending Member", ago(9), ahead(14), "Staff #017", "Awaiting documents",
          [("In Progress", ago(8)), ("Pending Member", ago(7))], [("Staff #017", "Requested missing documents from member.", ago(7, 10)), ("System", "Status set to Pending Member Confirmation.", ago(7, 10, 1))]),
        I("INS-0254", "U-1008", "Enquiry", "General / Property", "ETQ-2023-04412", "Government", "Does my house owner policy cover flood damage?", "Resolved", ago(25), None, "Staff #017", "Answered",
          [("In Progress", ago(24)), ("Resolved", ago(20))], [("Staff #017", "Confirmed flood is covered under the special perils extension.", ago(20))]),
        I("INS-0305", "U-1006", "Renewal", "Motor Takaful", "ETQ-2025-00410", "Government", "Renewal for motorcycle takaful.", "New", ago(2), ahead(5)),
        I("INS-0301", "U-1004", "Claim follow-up", "Medical & Health", "", "Government", "Hospital admission claim at Hospital Sultanah Bahiyah — want to know status.", "Pending Member", ago(3), None, "Staff #042", "Policy details incomplete",
          [("Pending Member", ago(3, 12))], [("System", "Incomplete policy details — flagged for manual verification.", ago(3, 12))]),
    ])

    def S(sid, uid, lang, intent, conf, outcome, msgs, at, esc=None):
        s = ChatSession(id=sid, user_id=uid, lang=lang, intent=intent, confidence=conf, outcome=outcome, started=at, low_conf=conf < 0.7)
        if esc:
            s.esc_status, s.esc_staff, s.esc_at, s.esc_reason = esc
        s.messages = [ChatMessage(sender=f, text=t, intent=i, conf=c, lang=lang, at=a) for f, t, i, c, a in msgs]
        return s
    db.session.add_all([
        S("S-9921", "U-1003", "en", "check_complaint_status", 0.92, "Answered", [("user", "what is the status of CMP-1038", None, None, ago(1, 9)), ("bot", 'Ticket #CMP-1038 — "Cannot log in to member portal" is currently **Assigned**, handled by Staff #042.', "check_complaint_status", 0.92, ago(1, 9))], ago(1, 9)),
        S("S-9920", "U-1004", "bm", "ask_renewal_date", 0.88, "Answered", [("user", "bila polisi saya tamat", None, None, ago(1, 11)), ("bot", "Anda akan menerima peringatan automatik 30, 14 dan 3 hari sebelum tarikh pembaharuan Etiqa.", "ask_renewal_date", 0.88, ago(1, 11))], ago(1, 11)),
        S("S-9918", "U-1005", "en", "ask_discount_eligibility", 0.64, "Escalated", [("user", "Ada diskaun untuk sektor?", None, None, ago(2, 15)), ("bot", "Discount depends on your sector. Let me connect you to staff.", "ask_discount_eligibility", 0.64, ago(2, 15)), ("system", "Escalated → complaint form opened", None, None, ago(2, 15))], ago(2, 15),
          ("Resolved", "Staff #017", ago(2, 15), "Low confidence (0.64)")),
        S("S-9915", "U-1002", "bm", "escalate_to_staff", 0.95, "Escalated", [("user", "saya nak cakap dengan staf, caj dua kali", None, None, ago(0, 9, 40)), ("bot", "Saya boleh hubungkan anda dengan kakitangan CODEX.", "escalate_to_staff", 0.95, ago(0, 9, 40)), ("system", "Chat escalated to CODEX staff", None, None, ago(0, 9, 41))], ago(0, 9, 40),
          ("Waiting", None, ago(0, 9, 41), "Member requested staff")),
        S("S-9912", "U-1009", "en", "greeting_general", 0.99, "Answered", [("user", "hello", None, None, ago(3)), ("bot", "Hello! I'm the AI-CMS Assistant.", "greeting_general", 0.99, ago(3))], ago(3)),
        S("S-9908", "U-1006", "bm", "submit_insurance_enquiry", 0.71, "Redirected", [("user", "macam mana nak tuntut takaful motor", None, None, ago(4)), ("bot", "Anda boleh hantar pertanyaan melalui borang insurans.", "submit_insurance_enquiry", 0.71, ago(4))], ago(4)),
    ])
    for uid, kind, t, b, tb, bb, link, read, at in [
        ("U-1001", "status", "Complaint #CMP-1039 is In Progress", "Staff #042: A fix is being tested. We'll confirm once resolved.", "Aduan #CMP-1039 kini Dalam Proses", "Staff #042: Pembaikan sedang diuji. Kami akan maklumkan setelah selesai.", "/member/complaints/CMP-1039", False, ago(4, 15, 10)),
        ("U-1001", "status", "Complaint #CMP-1042 is Assigned", "Your complaint has been assigned to Staff #042.", "Aduan #CMP-1042 kini Ditugaskan", "Aduan anda telah ditugaskan kepada Staff #042.", "/member/complaints/CMP-1042", True, ago(3, 11)),
        ("U-1001", "info", "Welcome to AI-CMS", "You can now submit complaints, track tickets and chat with the bilingual assistant.", "Selamat datang ke AI-CMS", "Anda kini boleh menghantar aduan, menjejak tiket dan bersembang dengan pembantu dwibahasa.", "/member", True, ago(20)),
    ]:
        db.session.add(Notification(user_id=uid, kind=kind, title=t, body=b, title_bm=tb, body_bm=bb, link=link, read=read, at=at))
    for at, u, r, a, t in [(ago(1, 16, 50), "Dr. Rushdi", "Admin", "Edited category", "Payment / Premium"), (ago(1, 9, 15), "Dr. Rushdi", "Admin", "Created user", "lee.w@codex.my"),
                           (ago(2, 17, 42), "Staff #017", "Staff", "Closed case", "#INS-0254"), (ago(2, 10, 3), "System", "System", "Sent renewal reminder", "#INS-0312")]:
        db.session.add(AuditLog(at=at, user=u, role=r, action=a, target=t))
    db.session.add(Setting(key="aiOutage", value=False))
    db.session.add(Setting(key="otpForStaff", value=True))
    db.session.add(Setting(key="seq", value={"chat": 9922, "user": 1100}))
    db.session.add(Setting(key="mode", value="demo"))
    db.session.commit()


def _seed_empty():
    for mid, prod, no, d, prem in [("U-1001", "Motor Takaful", "ETQ-2025-00231", 12, "RM 1,184.00"), ("U-1001", "Medical & Health", "ETQ-2024-01190", 143, "RM 98.00 / month")]:
        db.session.add(Policy(member_id=mid, product=prod, policy_no=no, renewal=ahead(d), premium=prem))
    db.session.add(Notification(user_id="U-1001", kind="info", title="Welcome to AI-CMS", body="You can now submit complaints, track tickets and chat with the bilingual assistant.",
                                title_bm="Selamat datang ke AI-CMS", body_bm="Anda kini boleh menghantar aduan, menjejak tiket dan bersembang dengan pembantu dwibahasa.", link="/member", read=False, at=now()))
    db.session.add(Setting(key="aiOutage", value=False))
    db.session.add(Setting(key="otpForStaff", value=True))
    db.session.add(Setting(key="seq", value={"chat": 0, "user": 1100}))
    db.session.add(Setting(key="mode", value="live"))
    db.session.commit()


def seed_study_member(code):
    """Each usability-study participant gets their own member account with identical starting data (no cross-talk between participants)."""
    from .models import User as U
    seq = db.session.query(Setting).filter_by(key="seq").with_for_update().one(); v = dict(seq.value); v["user"] += 1; seq.value = v; db.session.flush()
    uid = f"U-{v['user']}"
    email = f"{code.lower()}-{v['user']}@study.aicms"
    u = U(id=uid, name=f"Participant {code}", short=code, email=email, password_hash=hashpw(DEMO_PASSWORD), role="member", status="Active",
          member_no=f"CODEX-{900000 + v['user']}", phone="+60 12-000 0000", sector="Government", is_study=True)
    db.session.add(u); db.session.flush()
    n = v["user"]
    c = C(f"CMP-{5000 + n}", uid, "Unable to update contact number", "I am unable to change my registered phone number in the profile page. The save button returns an error each time.",
          "Technical Issue", 0.61, "Urgent", "In Progress", "Staff #042", ago(6, 10, 4), [("Assigned", ago(5, 9)), ("In Progress", ago(4, 15))],
          [("Staff #042", "staff", False, "Thanks for reporting. We are reviewing the profile update error.", ago(5, 9, 30))])
    db.session.add(c)
    db.session.add(Policy(member_id=uid, product="Motor Takaful", policy_no=f"ETQ-2025-{n:05d}", renewal=ahead(12), premium="RM 1,184.00"))
    db.session.add(Policy(member_id=uid, product="Medical & Health", policy_no=f"ETQ-2024-{n + 1:05d}", renewal=ahead(143), premium="RM 98.00 / month"))
    db.session.add(Notification(user_id=uid, kind="status", title=f"Complaint #{c.id} is In Progress", body="Staff #042: We are reviewing the profile update error.",
                                title_bm=f"Aduan #{c.id} kini Dalam Proses", body_bm="Staff #042: Kami sedang menyemak ralat kemas kini profil.", link=f"/member/complaints/{c.id}", at=ago(4, 15)))
    db.session.commit()
    return u, c.id
