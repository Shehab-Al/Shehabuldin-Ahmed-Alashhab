"""AI-CMS API test suite — each test names the SRS requirement it verifies."""
import io
import time
import pytest
from conftest import _login

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def new_complaint(client, h, subject="Charged twice for premium", desc="I was charged RM120 twice for my monthly motor takaful premium, please refund."):
    r = client.post("/api/complaints", json={"subject": subject, "description": desc, "lang": "en"}, headers=h)
    assert r.status_code == 201, r.get_json()
    return r.get_json()


# ---------------------------------------------------------------- Authentication (FR 1.1–1.4, NFR 4.x)
class TestAuth:
    def test_member_login_returns_token(self, client):  # FR 1.1
        r = client.post("/api/auth/login", json={"email": "s.ahmed@codex.my", "password": "demo123"})
        assert r.status_code == 200 and r.get_json()["token"] and r.get_json()["user"]["role"] == "member"

    def test_wrong_password_rejected(self, client):  # UC_ACC_01 alt
        r = client.post("/api/auth/login", json={"email": "s.ahmed@codex.my", "password": "nope"})
        assert r.status_code == 401 and "Invalid" in r.get_json()["error"]

    def test_unknown_email_same_message(self, client):  # no account enumeration
        r = client.post("/api/auth/login", json={"email": "ghost@codex.my", "password": "x"})
        assert r.status_code == 401 and r.get_json()["error"] == "Invalid email or password."

    def test_lockout_after_five_failures(self, client):  # NFR 4 (brute-force protection)
        for _ in range(5):
            client.post("/api/auth/login", json={"email": "z.aminah@gmail.com", "password": "bad"})
        r = client.post("/api/auth/login", json={"email": "z.aminah@gmail.com", "password": "demo123"})
        assert r.status_code == 429

    def test_staff_requires_otp(self, client):  # FR 1.4
        j = client.post("/api/auth/login", json={"email": "husna@codex.my", "password": "demo123"}).get_json()
        assert j["otpRequired"] and "token" not in j

    def test_wrong_otp_rejected_then_correct_accepted(self, client):  # FR 1.4
        j = client.post("/api/auth/login", json={"email": "husna@codex.my", "password": "demo123"}).get_json()
        bad = "000000" if j["demoCode"] != "000000" else "111111"
        assert client.post("/api/auth/verify-otp", json={"challenge": j["challenge"], "code": bad}).status_code == 400
        ok = client.post("/api/auth/verify-otp", json={"challenge": j["challenge"], "code": j["demoCode"]})
        assert ok.status_code == 200 and ok.get_json()["user"]["role"] == "staff"

    def test_otp_is_emailed(self, client, admin):  # FR 1.4 delivery
        client.post("/api/auth/login", json={"email": "lee.w@codex.my", "password": "demo123"})
        out = client.get("/api/bootstrap", headers=admin).get_json()["outbox"]
        assert any(o["to"] == "lee.w@codex.my" and "verification code" in o["subject"].lower() for o in out)

    def test_no_token_401(self, client):
        assert client.get("/api/bootstrap").status_code == 401

    def test_tampered_token_401(self, client, member):
        bad = {"Authorization": member["Authorization"][:-3] + "abc"}
        assert client.get("/api/bootstrap", headers=bad).status_code == 401

    def test_passwords_are_bcrypt_hashed(self, app):  # NFR 4.2
        from aicms.models import User
        with app.app_context():
            u = User.query.filter_by(email="s.ahmed@codex.my").first()
            assert u.password_hash.startswith("$2") and "demo123" not in u.password_hash

    def test_register_and_login(self, client):  # FR 1.1 (registration)
        r = client.post("/api/auth/register", json={"name": "Aisyah Kamal", "email": "aisyah@test.my", "phone": "+60125550101", "memberNo": "CODEX-300001", "sector": "Private", "password": "Secure#2026"})
        assert r.status_code == 201
        assert client.post("/api/auth/register", json={"name": "Aisyah Kamal", "email": "aisyah@test.my", "phone": "+60125550101", "memberNo": "CODEX-300001", "sector": "Private", "password": "Secure#2026"}).status_code == 409
        assert client.post("/api/auth/login", json={"email": "aisyah@test.my", "password": "Secure#2026"}).status_code == 200

    def test_forgot_password_neutral(self, client):  # FR 1.3
        a = client.post("/api/auth/forgot", json={"email": "s.ahmed@codex.my"}).get_json()
        b = client.post("/api/auth/forgot", json={"email": "nobody@x.my"}).get_json()
        assert a == b == {"ok": True}


# ---------------------------------------------------------------- Role-based access (FR 1.2, NFR 4.1)
class TestRBAC:
    def test_member_cannot_patch_complaints(self, client, member):
        assert client.patch("/api/complaints/CMP-1039", json={"status": "Resolved"}, headers=member).status_code == 403

    def test_member_cannot_reach_admin(self, client, member):
        assert client.post("/api/admin/categories", json={"name": "X"}, headers=member).status_code == 403

    def test_staff_cannot_reach_admin(self, client, staff):
        assert client.post("/api/admin/users", json={}, headers=staff).status_code == 403

    def test_member_sees_only_own_data(self, client, member):
        j = client.get("/api/bootstrap", headers=member).get_json()
        assert j["complaints"] and all(c["memberId"] == "U-1001" for c in j["complaints"])
        assert len(j["users"]) == 1 and "audit" not in j and "outbox" not in j

    def test_member_cannot_reply_to_others_complaint(self, client, member):
        assert client.post("/api/complaints/CMP-1038/reply", json={"text": "hi"}, headers=member).status_code == 404

    def test_internal_notes_hidden_from_member(self, client, member, staff):
        m = [c for c in client.get("/api/bootstrap", headers=member).get_json()["complaints"] if c["id"] == "CMP-1039"][0]
        s = [c for c in client.get("/api/bootstrap", headers=staff).get_json()["complaints"] if c["id"] == "CMP-1039"][0]
        assert not any(r["internal"] for r in m["responses"]) and any(r["internal"] for r in s["responses"])


# ---------------------------------------------------------------- Complaints (FR 2.1–2.8, NFR 3.2)
class TestComplaints:
    def test_validation(self, client, member):
        assert client.post("/api/complaints", json={"subject": "Hi", "description": "short"}, headers=member).status_code == 400

    def test_create_classifies_and_sets_sla(self, client, member):  # FR 2.1–2.4
        c = new_complaint(client, member)
        assert c["id"].startswith("CMP-") and c["category"] == "Payment / Premium" and 0 < c["confidence"] <= 1
        assert c["priority"] == "High" and c["status"] == "New" and c["dueAt"] and c["routing"]

    def test_bm_complaint_classified(self, client, member):  # FR 2.3, NFR 1.2
        c = new_complaint(client, member, "Tidak boleh log masuk", "Saya tidak dapat log masuk ke aplikasi telefon, keluar mesej ralat setiap kali.")
        assert c["category"] == "Technical Issue"

    def test_outage_still_accepts(self, client, member, admin):  # NFR 3.2
        client.put("/api/admin/settings", json={"aiOutage": True}, headers=admin)
        c = new_complaint(client, member, "Outage test complaint", "Testing that submission works while the AI classifier is down.")
        client.put("/api/admin/settings", json={"aiOutage": False}, headers=admin)
        assert c["category"] == "Unclassified" and c["manualTriage"] and c["aiAvailable"] is False

    def test_valid_and_invalid_transitions(self, client, member, staff):  # state machine Fig. 6
        c = new_complaint(client, member)
        assert client.patch(f"/api/complaints/{c['id']}", json={"status": "Resolved"}, headers=staff).status_code == 409
        r = client.patch(f"/api/complaints/{c['id']}", json={"assignee": "Staff #042"}, headers=staff).get_json()
        assert r["status"] == "Assigned"  # assignment auto-advances New → Assigned
        r = client.patch(f"/api/complaints/{c['id']}", json={"status": "In Progress"}, headers=staff).get_json()
        assert r["status"] == "In Progress"
        r = client.patch(f"/api/complaints/{c['id']}", json={"status": "Resolved", "reply": "Refunded."}, headers=staff).get_json()
        assert r["status"] == "Resolved" and r["resolvedAt"] and r["verified"]

    def test_status_change_notifies_and_emails(self, client, member, staff, admin):  # FR 2.8
        c = new_complaint(client, member)
        client.patch(f"/api/complaints/{c['id']}", json={"assignee": "Staff #042"}, headers=staff)
        notes = client.get("/api/bootstrap", headers=member).get_json()["notifications"]
        assert any(f"{c['id']} is Assigned" in n["title"] for n in notes)
        out = client.get("/api/bootstrap", headers=admin).get_json()["outbox"]
        assert any(c["id"] in o["subject"] and o["to"] == "s.ahmed@codex.my" for o in out)

    def test_member_reply_reopens_pending(self, client, member, staff):
        c = new_complaint(client, member)
        for p in ({"assignee": "Staff #042"}, {"status": "Pending Member", "reply": "Which month?"}):
            client.patch(f"/api/complaints/{c['id']}", json=p, headers=staff)
        r = client.post(f"/api/complaints/{c['id']}/reply", json={"text": "November"}, headers=member).get_json()
        assert r["status"] == "In Progress"

    def test_csat_only_after_resolution(self, client, member):
        c = new_complaint(client, member)
        assert client.post(f"/api/complaints/{c['id']}/feedback", json={"rating": 5}, headers=member).status_code == 400
        r = client.post("/api/complaints/CMP-0968/feedback", json={"rating": 9}, headers=member)
        assert r.status_code == 400
        r = client.post("/api/complaints/CMP-0968/feedback", json={"rating": 5, "comment": "Great"}, headers=member).get_json()
        assert r["csat"] == 5

    def test_staff_override_creates_training_label(self, client, member, staff):  # AI improvement loop
        c = new_complaint(client, member, "Question about my policy", "I would like some general information about my account please.")
        r = client.patch(f"/api/complaints/{c['id']}", json={"category": "General Enquiries"}, headers=staff).get_json()
        assert r["overridden"] and r["verified"] and not r["manualTriage"]

    def test_classify_preview(self, client, member):
        r = client.post("/api/classify", json={"subject": "OTP not received", "description": "Cannot log in, OTP never arrives"}, headers=member).get_json()
        assert r["category"] == "Technical Issue" and r["scores"][0]["p"] >= r["scores"][1]["p"]


# ---------------------------------------------------------------- Insurance (FR 4.x)
class TestInsurance:
    def test_missing_policy_ref_flagged(self, client, member):  # UC_INS_01 alt
        r = client.post("/api/insurance", json={"type": "Renewal", "product": "Motor Takaful", "details": "Please renew my motorcycle cover."}, headers=member)
        j = r.get_json(); assert r.status_code == 201 and j["status"] == "Pending Member" and j["flagged"]

    def test_bad_policy_format(self, client, member):
        r = client.post("/api/insurance", json={"type": "Enquiry", "product": "Motor Takaful", "policyRef": "123", "details": "Is windscreen covered?"}, headers=member)
        assert r.status_code == 400

    def test_valid_request_and_staff_followup(self, client, member, staff):  # FR 4.3, 4.5
        j = client.post("/api/insurance", json={"type": "Enquiry", "product": "Medical & Health", "policyRef": "ETQ-2024-01190", "details": "Is physiotherapy covered under my plan?"}, headers=member).get_json()
        assert j["status"] == "New"
        assert client.patch(f"/api/insurance/{j['id']}", json={"status": "Closed"}, headers=staff).status_code == 409
        r = client.patch(f"/api/insurance/{j['id']}", json={"status": "In Progress", "note": "Checking with Etiqa", "due": "2026-12-20"}, headers=staff).get_json()
        assert r["status"] == "In Progress" and r["notes"][-1]["text"] == "Checking with Etiqa" and r["due"].startswith("2026-12-20")

    def test_renewal_reminder_on_login(self, client):  # FR 4.4
        h = _login(client, "m.faiz@gmail.com")
        notes = client.get("/api/bootstrap", headers=h).get_json()["notifications"]
        assert any(n["kind"] == "renewal" for n in notes)


# ---------------------------------------------------------------- Chatbot (FR 3.x)
class TestChatbot:
    def test_bm_renewal_answer_uses_live_data(self, client, member):
        r = client.post("/api/chat", json={"message": "bila polisi motor saya tamat"}, headers=member).get_json()
        assert r["reply"]["lang"] == "bm" and "ETQ-2025-00231" in r["reply"]["text"] and r["reply"]["confidence"] >= 0.7

    def test_en_status_by_ticket(self, client, member):
        r = client.post("/api/chat", json={"message": "what is the status of CMP-1039"}, headers=member).get_json()
        assert "In Progress" in r["reply"]["text"]

    def test_other_members_ticket_not_disclosed(self, client, member):
        r = client.post("/api/chat", json={"message": "status of ticket CMP-1038"}, headers=member).get_json()
        assert "couldn't find" in r["reply"]["text"]

    def test_out_of_scope_escalates(self, client, member):  # §3.7.2 < 0.70
        r = client.post("/api/chat", json={"message": "what is the weather in alor setar today"}, headers=member).get_json()
        assert r["reply"]["confidence"] < 0.7 and r["reply"]["outcome"] == "Escalated"

    def test_escalation_handover(self, client, member, staff):  # FR 3.2–3.4
        sid = client.post("/api/chat", json={"message": "I want to talk to staff"}, headers=member).get_json()["sessionId"]
        e = client.post(f"/api/chat/{sid}/escalate", json={}, headers=member).get_json()
        assert e["escalation"]["status"] == "Waiting"
        s = client.post(f"/api/chat/{sid}/staff", json={"text": "Hello, how can I help?"}, headers=staff).get_json()
        assert s["escalation"]["status"] == "In Progress" and s["messages"][-1]["from"] == "staff"
        notes = client.get("/api/bootstrap", headers=member).get_json()["notifications"]
        assert any("replied in chat" in n["title"] for n in notes)

    def test_cannot_continue_another_users_session(self, client, member, member2):
        sid = client.post("/api/chat", json={"message": "hello"}, headers=member).get_json()["sessionId"]
        r = client.post("/api/chat", json={"message": "hello", "sessionId": sid}, headers=member2).get_json()
        assert r["sessionId"] != sid


# ---------------------------------------------------------------- Uploads
class TestUploads:
    def test_pdf_upload_and_owner_download(self, client, member, member2):
        r = client.post("/api/uploads", data={"file": (io.BytesIO(PDF), "receipt.pdf", "application/pdf")}, headers=member, content_type="multipart/form-data")
        assert r.status_code == 201
        a = r.get_json(); tok = member["Authorization"][7:]
        assert client.get(f"{a['url']}?t={tok}").data.startswith(b"%PDF")
        assert client.get(f"{a['url']}?t={member2['Authorization'][7:]}").status_code == 404

    def test_rejects_disguised_file(self, client, member):  # content signature check
        r = client.post("/api/uploads", data={"file": (io.BytesIO(b"MZ\x90\x00 evil"), "photo.png", "image/png")}, headers=member, content_type="multipart/form-data")
        assert r.status_code == 415

    def test_rejects_large_file(self, client, member):
        big = PDF + b"0" * (5 * 1024 * 1024 + 10)
        r = client.post("/api/uploads", data={"file": (io.BytesIO(big), "big.pdf", "application/pdf")}, headers=member, content_type="multipart/form-data")
        assert r.status_code == 413

    def test_complaint_with_attachment(self, client, member):
        a = client.post("/api/uploads", data={"file": (io.BytesIO(PDF), "statement.pdf", "application/pdf")}, headers=member, content_type="multipart/form-data").get_json()
        c = client.post("/api/complaints", json={"subject": "Wrong statement amount", "description": "My statement shows the wrong amount, see attached.", "attachmentId": a["id"]}, headers=member).get_json()
        assert c["attachment"]["name"] == "statement.pdf"


# ---------------------------------------------------------------- Administration (FR 5.x)
class TestAdmin:
    def test_category_duplicate_rejected(self, client, admin):
        assert client.post("/api/admin/categories", json={"name": "Membership & Shares", "sla": 4}, headers=admin).status_code == 200
        assert client.post("/api/admin/categories", json={"name": "payment / premium"}, headers=admin).status_code == 409

    def test_category_in_use_is_deactivated_not_deleted(self, client, admin):
        cats = client.get("/api/bootstrap", headers=admin).get_json()["categories"]
        pid = [c for c in cats if c["name"] == "Payment / Premium"][0]["id"]
        client.delete(f"/api/admin/categories/{pid}", headers=admin)
        cats = client.get("/api/bootstrap", headers=admin).get_json()["categories"]
        assert [c for c in cats if c["id"] == pid][0]["active"] is False
        client.put(f"/api/admin/categories/{pid}", json={"name": "Payment / Premium", "active": True, "sla": 3}, headers=admin)

    def test_kb_edit_changes_chatbot_answer(self, client, admin, member):  # Dependency 4
        kb = client.get("/api/bootstrap", headers=admin).get_json()["kb"]
        a = [x for x in kb if x["intent"] == "ask_discount_eligibility"][0]
        client.put(f"/api/admin/kb/{a['id']}", json={**a, "answer_en": "UPDATED: discount rules changed."}, headers=admin)
        r = client.post("/api/chat", json={"message": "am i eligible for a discount"}, headers=member).get_json()
        assert "UPDATED:" in r["reply"]["text"]

    def test_create_user_then_login(self, client, admin):
        r = client.post("/api/admin/users", json={"name": "Test Member Baru", "email": "baru@codex.my", "role": "member", "status": "Active"}, headers=admin)
        assert r.status_code == 200
        assert client.post("/api/auth/login", json={"email": "baru@codex.my", "password": "demo123"}).status_code == 200

    def test_admin_cannot_demote_self(self, client, admin):
        r = client.put("/api/admin/users/U-3001", json={"name": "Dr. Rushdi Idrus", "email": "rushdi@codex.my", "role": "member", "status": "Active"}, headers=admin)
        assert r.status_code == 400

    def test_audit_log_records_actions(self, client, admin):  # FR 5.3
        audit = client.get("/api/bootstrap", headers=admin).get_json()["audit"]
        actions = {a["action"] for a in audit}
        assert "Logged in" in actions and "Submitted complaint" in actions

    def test_csv_export(self, client, admin):  # FR 5.3
        r = client.get("/api/admin/export/complaints.csv", headers=admin)
        assert r.status_code == 200 and r.data.decode().startswith("ticket,") and "CMP-1039" in r.data.decode()

    def test_retrain_uses_verified_records(self, client, admin):
        m = client.post("/api/admin/ai/retrain", headers=admin).get_json()
        assert m["dataset"]["extra_verified"] >= 1 and m["lr"]["macroF1"] >= 0.7
        assert len(client.get("/api/bootstrap", headers=admin).get_json()["modelVersions"]) >= 2


# ---------------------------------------------------------------- Usability study support
class TestStudy:
    def test_requires_consent(self, client):
        assert client.post("/api/study/start", json={"profile": {}}).status_code == 400

    def test_isolated_participant_and_sus_score(self, client):
        r = client.post("/api/study/start", json={"profile": {"consent": True, "age": "25–34"}}).get_json()
        h = {"Authorization": "Bearer " + r["token"]}
        j = client.get("/api/bootstrap", headers=h).get_json()
        assert [c["id"] for c in j["complaints"]] == [r["ticket"]] and len(j["policies"]) == 2
        s = client.post(f"/api/study/{r['studyId']}/finish", json={"sus": [5, 1, 5, 1, 5, 1, 5, 1, 5, 1], "tasks": [{"task": "T1", "success": True, "timeSec": 40, "seq": 6}]}).get_json()
        assert s["susScore"] == 100.0
        assert client.post(f"/api/study/{r['studyId']}/finish", json={"sus": [3] * 10}).status_code == 404  # cannot submit twice

    def test_neutral_answers_give_50(self, client):
        r = client.post("/api/study/start", json={"profile": {"consent": True}}).get_json()
        assert client.post(f"/api/study/{r['studyId']}/finish", json={"sus": [3] * 10}).get_json()["susScore"] == 50.0


# ---------------------------------------------------------------- AI quality & performance (NFR 2.x, 7.x)
class TestQuality:
    def test_classifier_meets_f1_target(self, client, admin):  # NFR 7.1
        m = client.get("/api/admin/ai/metrics", headers=admin).get_json()
        assert m["classifier"]["lr"]["macroF1"] >= 0.70

    def test_chatbot_meets_accuracy_target(self, client, admin):  # NFR 7.2
        assert client.get("/api/admin/ai/metrics", headers=admin).get_json()["chatbot"]["accuracy"] >= 0.85

    def test_classification_under_5s(self, client, member):  # NFR 2.2
        t0 = time.time(); client.post("/api/classify", json={"subject": "x" * 10, "description": "premium charged twice " * 20}, headers=member)
        assert time.time() - t0 < 5

    def test_bootstrap_under_3s(self, client, admin):  # NFR 2.1
        t0 = time.time(); client.get("/api/bootstrap", headers=admin); assert time.time() - t0 < 3

    def test_security_headers(self, client):
        r = client.get("/api/health")
        assert r.headers["X-Content-Type-Options"] == "nosniff" and r.headers["Cache-Control"] == "no-store"


class TestStartEmpty:
    def test_start_empty_then_member_to_staff_flow(self, client, admin):
        from conftest import _login
        assert client.post("/api/admin/start-empty", headers=admin).status_code == 200
        a = _login(client, "rushdi@codex.my")
        boot = client.get("/api/bootstrap", headers=a).get_json()
        assert boot["complaints"] == [] and boot["insurance"] == []
        m = _login(client, "s.ahmed@codex.my")
        c = new_complaint(client, m, "Charged twice", "My premium was deducted twice this month, please refund the extra RM120.")
        assert c["id"] == "CMP-0001"
        st = _login(client, "husna@codex.my")
        assert [x["id"] for x in client.get("/api/bootstrap", headers=st).get_json()["complaints"]] == ["CMP-0001"]

    def test_reset_demo_restores_samples(self, client, admin):
        from conftest import _login
        client.post("/api/admin/start-empty", headers=admin)
        a = _login(client, "rushdi@codex.my")
        assert client.post("/api/admin/reset-demo", headers=a).status_code == 200
        a = _login(client, "rushdi@codex.my")
        assert len(client.get("/api/bootstrap", headers=a).get_json()["complaints"]) > 5
