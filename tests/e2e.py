"""AI-CMS end-to-end functional test suite (Playwright, Chromium headless).
Each test maps to SRS requirements. Writes tests/results.json for the Field Testing Report."""
import json, time, re, traceback, sys
from playwright.sync_api import sync_playwright, expect

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:5000/'
RESULTS = []
expect.set_options(timeout=6000)

def case(tid, title, req):
    def deco(fn):
        fn.meta = (tid, title, req); return fn
    return deco

def login(pg, email, pw='demo123'):
    pg.goto(BASE + '#/login'); pg.fill('#email', email); pg.fill('#pw', pw); pg.click('button:has-text("LOG IN")')

def otp_from_toast(pg):
    t = pg.locator('.toast').filter(has_text='code is').first.inner_text()
    return re.search(r'(\d{6})', t).group(1)

def login_staff(pg, email='husna@codex.my'):
    login(pg, email); pg.wait_for_url('**/verify')
    code = otp_from_toast(pg)
    for i, ch in enumerate(code): pg.locator('.otp input').nth(i).fill(ch)
    pg.click('button:has-text("VERIFY")')

def submit_complaint(pg, subj, desc):
    pg.goto(BASE + '#/member/complaints/new'); pg.fill('#cs', subj); pg.fill('#cd', desc)
    pg.click('button:has-text("Submit Complaint")'); pg.wait_for_url('**/submitted', timeout=8000)
    return pg.locator('[data-testid=ticket-id]').inner_text().strip('#')

def chat(pg, text):
    pg.wait_for_selector('[data-testid=chat-input]'); pg.wait_for_selector('.bubble.bot'); pg.wait_for_timeout(300)
    n = pg.locator('.bubble.bot:not(.typing)').count()
    pg.fill('[data-testid=chat-input]', text); pg.press('[data-testid=chat-input]', 'Enter')
    pg.wait_for_function(f"document.querySelectorAll('.bubble.bot:not(.typing)').length > {n}", timeout=6000)
    return pg.locator('.bubble.bot:not(.typing)').last.inner_text()

# ------------------------------------------------------------------ tests
@case('TC01', 'Invalid credentials are rejected with an error message', 'FR 1.1, UC_ACC_01 alt. flow')
def t01(ctx):
    pg = ctx.new_page(); login(pg, 's.ahmed@codex.my', 'wrongpass')
    expect(pg.locator('.alert.err')).to_contain_text('Invalid email or password'); assert '/login' in pg.url

@case('TC02', 'Member login redirects to the member dashboard (role-based redirect)', 'FR 1.1, 1.2')
def t02(ctx):
    pg = ctx.new_page(); login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member'); expect(pg.locator('h1')).to_contain_text('Welcome back')

@case('TC03', 'Staff login requires email OTP; wrong code rejected, correct code accepted', 'FR 1.4')
def t03(ctx):
    pg = ctx.new_page(); login(pg, 'husna@codex.my'); pg.wait_for_url('**/verify')
    code = otp_from_toast(pg); wrong = '000000' if code != '000000' else '111111'
    for i, ch in enumerate(wrong): pg.locator('.otp input').nth(i).fill(ch)
    pg.click('button:has-text("VERIFY")'); expect(pg.locator('.err-msg')).to_contain_text('Incorrect code')
    for i, ch in enumerate(code): pg.locator('.otp input').nth(i).fill(ch)
    pg.click('button:has-text("VERIFY")'); pg.wait_for_url('**/staff'); expect(pg.locator('h1')).to_have_text('Operational Service Dashboard')

@case('TC04', 'Role-based access control blocks a member from admin pages', 'FR 1.2, NFR 4.1')
def t04(ctx):
    pg = ctx.new_page(); login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member')
    pg.goto(BASE + '#/admin/users'); pg.wait_for_timeout(400)
    assert '/admin' not in pg.url, pg.url; expect(pg.locator('.toast')).to_contain_text('Access denied')

@case('TC05', 'Submit EN complaint → unique ticket ID + AI category (Payment) with confidence', 'FR 2.1, 2.2, 2.3, 2.4')
def t05(ctx):
    pg = ctx.new_page(); login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member')
    tid = submit_complaint(pg, 'Charged twice for premium', 'I was charged RM120 twice for my monthly motor takaful premium, please refund.')
    assert re.match(r'CMP-\d{4}$', tid), tid
    expect(pg.locator('.badge.b-ai')).to_have_text('Payment / Premium'); expect(pg.locator('.badge.b-conf')).to_contain_text('Confidence')

@case('TC06', 'Submit BM complaint → classified as Technical Issue', 'FR 2.1, 2.3; NFR 1.2')
def t06(ctx):
    pg = ctx.new_page(); login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member')
    submit_complaint(pg, 'Tidak boleh log masuk', 'Saya tidak dapat log masuk ke aplikasi telefon, keluar mesej ralat setiap kali.')
    expect(pg.locator('.badge.b-ai')).to_have_text('Technical Issue')

@case('TC07', 'Complaint form validation highlights missing fields', 'UC_COM_01 alt. flow')
def t07(ctx):
    pg = ctx.new_page(); login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member')
    pg.goto(BASE + '#/member/complaints/new'); pg.click('button:has-text("Submit Complaint")')
    expect(pg.locator('.err-msg')).to_have_count(2); assert '/new' in pg.url

@case('TC08', 'Classifier outage: complaint still accepted and flagged for manual triage', 'NFR 3.2, 3.1')
def t08(ctx):
    a = ctx.new_page(); login_staff(a, 'rushdi@codex.my'); a.wait_for_url('**/admin')
    a.goto(BASE + '#/admin/ai'); a.click('[data-testid=outage-toggle]'); expect(a.locator('.alert.err')).to_contain_text('SIMULATED OUTAGE')
    m = ctx.new_page(); login(m, 's.ahmed@codex.my'); m.wait_for_url('**/member')
    tid = submit_complaint(m, 'Outage test complaint', 'Testing that submission works while the AI classifier is down.')
    expect(m.locator('.alert.warn')).to_contain_text('manual triage')
    a.click('[data-testid=outage-toggle]')  # restore
    a.goto(BASE + f'#/staff/complaints'); a.wait_for_timeout(200)
    return f'ticket {tid} stored'

@case('TC09', 'Member tracks a complaint: search, detail view and status timeline', 'FR 2.6')
def t09(ctx):
    pg = ctx.new_page(); login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member')
    pg.goto(BASE + '#/member/complaints'); pg.fill('input[placeholder*="ticket"]', '1039')
    expect(pg.locator('[data-testid=my-complaints] tbody tr')).to_have_count(1); pg.click('text=#CMP-1039')
    expect(pg.locator('.timeline li')).to_have_count(5); expect(pg.locator('.timeline li.current .t')).to_have_text('In Progress')

@case('TC10', 'Chatbot (EN) answers ticket status from live data', 'FR 3.1, UC_CHAT_01')
def t10(ctx):
    pg = ctx.new_page(); login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member'); pg.goto(BASE + '#/member/chatbot')
    r = chat(pg, 'what is the status of CMP-1039'); assert 'In Progress' in r and 'CMP-1039' in r, r

@case('TC11', 'Chatbot (BM) detects Malay and answers renewal date in BM', 'FR 3.1; NFR 1.2; §3.7.2 language detection')
def t11(ctx):
    pg = ctx.new_page(); login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member'); pg.goto(BASE + '#/member/chatbot')
    r = chat(pg, 'bila polisi motor saya tamat'); assert 'Polisi Etiqa anda' in r and 'ETQ-2025-00231' in r, r

@case('TC12', 'Out-of-scope question → low confidence → escalation offered', 'FR 3.2; §3.7.2 (< 0.70)')
def t12(ctx):
    pg = ctx.new_page(); login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member'); pg.goto(BASE + '#/member/chatbot')
    r = chat(pg, 'what is the weather in alor setar today'); assert 'connect you to CODEX staff' in r, r

@case('TC13', 'Escalated chat appears live for staff; staff reply delivered to member', 'FR 3.2, 3.4 (handover)')
def t13(ctx):
    m = ctx.new_page(); login(m, 's.ahmed@codex.my'); m.wait_for_url('**/member'); m.goto(BASE + '#/member/chatbot')
    chat(m, 'I want to talk to staff about my premium'); m.click('.acts button:has-text("Confirm")')
    expect(m.locator('.bubble.system')).to_contain_text('escalated')
    s = ctx.new_page(); login_staff(s); s.wait_for_url('**/staff'); s.goto(BASE + '#/staff/escalations')
    s.locator('.list-row', has_text='S. Ahmed').first.click(); s.fill('[data-testid=staff-reply]', 'Hello, Staff 042 here. Checking your premium now.'); s.press('[data-testid=staff-reply]', 'Enter')
    m.bring_to_front(); expect(m.locator('.bubble.staff')).to_contain_text('Checking your premium', timeout=6000)

@case('TC14', 'Staff assigns & progresses a complaint; member notified of status change', 'FR 2.5, 2.8; UC_COM_02')
def t14(ctx):
    s = ctx.new_page(); login_staff(s); s.wait_for_url('**/staff'); s.goto(BASE + '#/staff/complaints/CMP-1043')
    s.locator('label:has-text("Assign to") + select').select_option('Staff #042')
    s.click('[data-testid=save-notify]'); expect(s.locator('.page-head .badge')).to_have_text('Assigned')
    s.select_option('[data-testid=status-select]', 'In Progress'); s.fill('input[placeholder*="response to member"]', 'We are checking the RM45 difference.'); s.click('button:has-text("Send")')
    expect(s.locator('.page-head .badge')).to_have_text('In Progress')
    m = ctx.new_page(); login(m, 's.ahmed@codex.my'); m.wait_for_url('**/member'); m.goto(BASE + '#/member/notifications')
    expect(m.locator('.notif').first).to_contain_text('CMP-1043 is In Progress')

@case('TC15', 'Invalid state transitions are not offered (New cannot jump to Resolved)', 'State machine Fig. 6')
def t15(ctx):
    s = ctx.new_page(); login_staff(s); s.wait_for_url('**/staff'); s.goto(BASE + '#/staff/complaints/CMP-1040')
    expect(s.locator('[data-testid=status-select]')).to_be_visible()
    opts = s.locator('[data-testid=status-select] option').all_inner_texts(); assert opts == ['New', 'Assigned'], opts
    s.click('button:has-text("Resolve & Close")'); expect(s.locator('.toast.warn')).to_contain_text('Not allowed yet')

@case('TC16', 'Insurance renewal without policy ref → flagged "Pending Member"', 'FR 4.1, UC_INS_01 alt. flow')
def t16(ctx):
    pg = ctx.new_page(); login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member'); pg.goto(BASE + '#/member/insurance/new')
    pg.select_option('#it', 'Renewal'); pg.select_option('#ip', 'Motor Takaful'); pg.fill('#id', 'Please renew my motorcycle cover.')
    pg.click('button:has-text("Submit Request")'); pg.wait_for_url('**/submitted')
    expect(pg.locator('.kv .badge')).to_have_text('Pending Member'); expect(pg.locator('.alert.warn')).to_be_visible()

@case('TC17', 'Insurance enquiry with valid policy ref → reference number, status New', 'FR 4.1, UC_INS_01')
def t17(ctx):
    pg = ctx.new_page(); login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member'); pg.goto(BASE + '#/member/insurance/new')
    pg.select_option('#it', 'Enquiry'); pg.select_option('#ip', 'Medical & Health'); pg.fill('#ir', 'ETQ-2024-01190'); pg.fill('#id', 'Is physiotherapy covered under my plan?')
    pg.click('button:has-text("Submit Request")'); pg.wait_for_url('**/submitted')
    assert re.match(r'#INS-\d{4}', pg.locator('[data-testid=ins-id]').inner_text()); expect(pg.locator('.kv .badge')).to_have_text('New')

@case('TC18', 'Staff records claim follow-up note & status; member sees history', 'FR 4.3, 4.5; UC_INS_02')
def t18(ctx):
    s = ctx.new_page(); login_staff(s); s.wait_for_url('**/staff'); s.goto(BASE + '#/staff/insurance/INS-0312')
    s.locator('label:has-text("Status") + select').select_option('In Progress'); s.fill('textarea', 'Renewal quotation requested from Etiqa.')
    s.click('button:has-text("Save & Notify Member")'); expect(s.locator('.msg').last).to_contain_text('Renewal quotation requested')
    m = ctx.new_page(); login(m, 's.ahmed@codex.my'); m.wait_for_url('**/member'); m.goto(BASE + '#/member/insurance'); m.click('text=#INS-0312')
    expect(m.locator('.msg').last).to_contain_text('Renewal quotation requested')

@case('TC19', 'Language toggle switches the interface to BM and persists', 'NFR 1.2')
def t19(ctx):
    pg = ctx.new_page(); login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member')
    pg.click('.header .lang-toggle button:has-text("BM")'); expect(pg.locator('.nav-link').nth(1)).to_have_text('Hantar Aduan')
    pg.reload(); expect(pg.locator('.nav-link').nth(2)).to_have_text('Jejak Aduan'); pg.click('.header .lang-toggle button:has-text("EN")')

@case('TC20', 'Admin creates a category; duplicate names are rejected', 'FR 5.2, UC_ADM_01 alt. flow')
def t20(ctx):
    a = ctx.new_page(); login_staff(a, 'rushdi@codex.my'); a.wait_for_url('**/admin'); a.goto(BASE + '#/admin/categories')
    a.click('button:has-text("Add Category")'); a.locator('.modal input').first.fill('Membership & Shares'); a.click('.modal-foot button:has-text("Save")')
    expect(a.locator('tbody')).to_contain_text('Membership & Shares')
    a.click('button:has-text("Add Category")'); a.locator('.modal input').first.fill('payment / premium'); a.click('.modal-foot button:has-text("Save")')
    expect(a.locator('.modal .err-msg')).to_contain_text('already exists')

@case('TC21', 'Admin edits a knowledge-base answer → chatbot uses the new answer', 'FR 5.2; Dependency 4')
def t21(ctx):
    a = ctx.new_page(); login_staff(a, 'rushdi@codex.my'); a.wait_for_url('**/admin'); a.goto(BASE + '#/admin/knowledge')
    a.click('text=Sector discount guide'); a.locator('label:has-text("Answer (EN)") + textarea').fill('UPDATED: Government staff get 15% off; contact the Etiqa desk for details.')
    a.click('button:has-text("Save Article")')
    m = ctx.new_page(); login(m, 's.ahmed@codex.my'); m.wait_for_url('**/member'); m.goto(BASE + '#/member/chatbot')
    r = chat(m, 'am i eligible for a discount'); assert 'UPDATED:' in r, r

@case('TC22', 'Admin creates a user account who can then log in', 'FR 5.2, UC_ADM_01')
def t22(ctx):
    a = ctx.new_page(); login_staff(a, 'rushdi@codex.my'); a.wait_for_url('**/admin'); a.goto(BASE + '#/admin/users')
    a.click('button:has-text("Add User")'); inputs = a.locator('.modal input')
    inputs.nth(0).fill('Test Member Baru'); inputs.nth(1).fill('baru@codex.my'); a.click('.modal-foot button:has-text("Save")')
    a.fill('input[placeholder*="Name, email"]', 'baru'); expect(a.locator('tbody')).to_contain_text('baru@codex.my')
    m = ctx.new_page(); login(m, 'baru@codex.my'); m.wait_for_url('**/member')

@case('TC23', 'Audit log records administrative and service actions', 'FR 5.3')
def t23(ctx):
    a = ctx.new_page(); login_staff(a, 'rushdi@codex.my'); a.wait_for_url('**/admin'); a.goto(BASE + '#/admin/audit')
    a.fill('input[placeholder*="User, action"]', 'Logged in'); expect(a.locator('tbody tr').first).to_contain_text('Logged in')

@case('TC24', 'Reports export as CSV', 'FR 5.3')
def t24(ctx):
    a = ctx.new_page(); login_staff(a, 'rushdi@codex.my'); a.wait_for_url('**/admin'); a.goto(BASE + '#/admin/audit')
    with a.expect_download() as d: a.click('button:has-text("Complaints (CSV)")')
    path = d.value.path(); txt = open(path).read(); assert txt.startswith('ticket,') and 'CMP-1039' in txt

@case('TC25', 'New member self-registration then login', 'FR 1.1; UC_ACC_01 (Register)')
def t25(ctx):
    pg = ctx.new_page(); pg.goto(BASE + '#/register')
    pg.fill('#rn', 'Aisyah Binti Kamal'); pg.fill('#re', 'aisyah@test.my'); pg.fill('#rp', '+60 12-555 0101'); pg.fill('#rm', 'CODEX-300001')
    pg.select_option('#rs', 'Private'); pg.fill('#rpw', 'Secure#2026'); pg.fill('#rc', 'Secure#2026'); pg.check('input[type=checkbox]')
    pg.click('button:has-text("Create account")'); pg.wait_for_url('**/login'); login(pg, 'aisyah@test.my', 'Secure#2026'); pg.wait_for_url('**/member')

@case('TC26', 'Password reset request shows neutral confirmation', 'FR 1.3')
def t26(ctx):
    pg = ctx.new_page(); pg.goto(BASE + '#/reset'); pg.fill('#remail', 'someone@codex.my'); pg.click('button:has-text("SEND RESET LINK")')
    expect(pg.locator('.alert.ok')).to_contain_text('If the email exists')

@case('TC27', 'Renewal reminder generated on login for policies due ≤ 30 days', 'FR 4.4')
def t27(ctx):
    pg = ctx.new_page(); login(pg, 'm.faiz@gmail.com'); pg.wait_for_url('**/member'); pg.goto(BASE + '#/member/notifications')
    expect(pg.locator('.notif').first).to_contain_text('renews in');

@case('TC28', 'Staff can filter complaint queue by category/status/manual-triage', 'FR 2.7')
def t28(ctx):
    s = ctx.new_page(); login_staff(s); s.wait_for_url('**/staff'); s.goto(BASE + '#/staff/complaints')
    expect(s.locator('[data-testid=complaint-queue] tbody tr').first).to_be_visible()
    s.locator('label:has-text("Category") + select').select_option('Technical Issue'); s.wait_for_timeout(200)
    rows = s.locator('[data-testid=complaint-queue] tbody tr'); assert rows.count() >= 2
    for i in range(rows.count()): assert 'Technical' in rows.nth(i).inner_text()
    s.locator('label:has-text("Category") + select').select_option(''); s.check('text=Show only manual-triage'); s.wait_for_timeout(200)
    for i in range(rows.count()):
        v = rows.nth(i).locator('td').nth(4).inner_text()
        assert v == 'offline' or float(v) < 0.6, v

@case('TC29', 'Mobile (390×844): responsive layout, drawer menu, no horizontal overflow', 'NFR 6.1')
def t29(ctx):
    pg = ctx.new_page(); pg.set_viewport_size({'width': 390, 'height': 844}); login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member')
    for r in ['/member', '/member/complaints', '/member/complaints/new', '/member/insurance']:
        pg.goto(BASE + '#' + r); pg.wait_for_timeout(250)
        ow = pg.evaluate('document.documentElement.scrollWidth - window.innerWidth'); assert ow <= 1, f'{r} overflow {ow}px'
    expect(pg.locator('.sidebar')).not_to_be_in_viewport(); pg.click('.menu-btn'); expect(pg.locator('.sidebar')).to_be_in_viewport()

@case('TC30', 'Performance: page response < 3 s; AI classification < 5 s', 'NFR 2.1, 2.2, 2.3')
def t30(ctx):
    pg = ctx.new_page(); t0 = time.time(); pg.goto(BASE + '#/login'); pg.wait_for_selector('h1'); load = time.time() - t0
    login(pg, 's.ahmed@codex.my'); pg.wait_for_url('**/member')
    t1 = time.time(); pg.goto(BASE + '#/member/complaints'); pg.wait_for_selector('tbody tr'); nav = time.time() - t1
    pg.goto(BASE + '#/member/complaints/new'); pg.fill('#cs', 'Premium charged twice'); pg.fill('#cd', 'My premium was deducted two times this month.')
    t2 = time.time(); pg.wait_for_selector('.ai-box .badge'); clf_t = time.time() - t2
    assert load < 3 and nav < 3 and clf_t < 5, (load, nav, clf_t)
    return f'initial load {load:.2f}s · navigation {nav:.2f}s · live classification {clf_t:.2f}s (incl. 400 ms debounce, server round-trip)'

@case('TC31', 'Usability-study mode: isolated participant account, task banner, automatic task-success detection', 'NFR 1.4 (SUS evaluation support)')
def t31(ctx):
    pg = ctx.new_page(); pg.goto(BASE + '#/study')
    for sel, v in [('Age group', '25–34'), ('Gender', 'Female'), ('Highest education', "Bachelor's degree"), ('Digital literacy (self-rated)', 'Medium')]:
        pg.locator(f'label:has-text("{sel}") + select').select_option(v)
    pg.check('input[type=checkbox]'); pg.click('button:has-text("Start study")'); pg.wait_for_url('**/member')
    expect(pg.locator('[data-testid=study-banner]')).to_contain_text('Task 1/5')
    pg.click('[data-testid=study-banner] button:has-text("Skip")'); pg.locator('[data-testid=study-banner] button', has_text='4').click()
    expect(pg.locator('[data-testid=study-banner]')).to_contain_text('Task 2/5')
    pg.goto(BASE + '#/member/complaints'); pg.locator('[data-testid=my-complaints] tbody tr').first.click()
    expect(pg.locator('[data-testid=study-banner]')).to_contain_text('Task completed')

@case('TC32', 'Member rates a resolved complaint (CSAT 1–5); rating visible to staff', 'Service-quality feedback (new)')
def t32(ctx):
    m = ctx.new_page(); login(m, 's.ahmed@codex.my'); m.wait_for_url('**/member'); m.goto(BASE + '#/member/complaints/CMP-0968')
    m.locator('.stars button').nth(3).click(); m.fill('[data-testid=csat] input', 'Helpful staff'); m.click('[data-testid=csat] button:has-text("Submit")')
    expect(m.locator('.alert.ok')).to_contain_text('4/5')

@case('TC33', 'Complaint with a real PDF attachment; staff can open it', 'FR 2.1 (attachment), file storage')
def t33(ctx):
    import tempfile, os
    f = os.path.join(tempfile.mkdtemp(), 'receipt.pdf'); open(f, 'wb').write(b'%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF')
    m = ctx.new_page(); login(m, 's.ahmed@codex.my'); m.wait_for_url('**/member'); m.goto(BASE + '#/member/complaints/new')
    m.fill('#cs', 'Wrong amount on receipt'); m.fill('#cd', 'The receipt shows the wrong premium amount, see the attached PDF.')
    m.set_input_files('input[type=file]', f); expect(m.locator('.drop')).to_contain_text('receipt.pdf')
    m.click('button:has-text("Submit Complaint")'); m.wait_for_url('**/submitted', timeout=10000)
    tid = m.locator('[data-testid=ticket-id]').inner_text().strip('#')
    s = ctx.new_page(); login_staff(s); s.wait_for_url('**/staff'); s.goto(BASE + f'#/staff/complaints/{tid}')
    href = s.locator('a:has-text("receipt.pdf")').get_attribute('href')
    r = s.request.get(href if href.startswith('http') else BASE + href.lstrip('./')); assert r.ok and r.body().startswith(b'%PDF'), r.status

@case('TC34', 'Two devices: a staff browser sees a member\'s new complaint appear live (no reload)', 'Multi-user / shared database')
def t34(ctx):
    browser = ctx.browser; other = browser.new_context(viewport={'width': 390, 'height': 844})
    s = ctx.new_page(); login_staff(s); s.wait_for_url('**/staff'); s.goto(BASE + '#/staff/complaints')
    m = other.new_page(); login(m, 'siew.lee@gmail.com'); m.wait_for_url('**/member')
    tid = submit_complaint(m, 'Live update check from phone', 'Submitted from a phone-sized browser to test live updates on the staff queue.')
    expect(s.locator('[data-testid=complaint-queue]')).to_contain_text(tid.replace('CMP-', '#'), timeout=12000)
    other.close()
    return f'{tid} appeared in the staff queue without reloading'

@case('TC35', 'Staff confirms the AI category; admin retrains the model on verified cases', 'AI continuous improvement (new)')
def t35(ctx):
    s = ctx.new_page(); login_staff(s); s.wait_for_url('**/staff'); s.goto(BASE + '#/staff/complaints/CMP-1040')
    s.click('[data-testid=confirm-ai]'); expect(s.locator('.ai-box')).to_contain_text('verified')
    a = ctx.new_page(); login_staff(a, 'rushdi@codex.my'); a.wait_for_url('**/admin'); a.goto(BASE + '#/admin/ai')
    a.click('text=Model versions & retraining'); a.click('[data-testid=retrain]')
    expect(a.locator('.toast', has_text='Model retrained')).to_be_visible(timeout=20000)

@case('TC36', 'Public landing page shows live service statistics and sign-in', 'Public access (new)')
def t36(ctx):
    pg = ctx.new_page(); pg.goto(BASE + '#/'); expect(pg.locator('h1')).to_contain_text('Complaints and insurance')
    expect(pg.locator('.l-stats')).not_to_contain_text('—\ncomplaints'); pg.click('[data-testid=landing-signin]'); pg.wait_for_url('**/login')

TESTS = [v for k, v in sorted(globals().items()) if k.startswith('t') and k[1:].isdigit()]

with sync_playwright() as p:
    b = p.chromium.launch()
    for fn in TESTS:
        tid, title, req = fn.meta
        ctx = b.new_context(viewport={'width': 1280, 'height': 800}, accept_downloads=True)
        errors = []
        ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e))))
        t0 = time.time(); status, note = 'PASS', ''
        try:
            out = fn(ctx); note = out or ''
            if errors: status, note = 'FAIL', 'JS error: ' + errors[0]
        except Exception as e:
            status, note = 'FAIL', (str(e).splitlines() or [repr(e)])[0][:300]
            try: ctx.pages[-1].screenshot(path=f'tests/fail_{tid}.png')
            except Exception: pass
        dur = time.time() - t0
        RESULTS.append({'id': tid, 'title': title, 'req': req, 'status': status, 'seconds': round(dur, 2), 'note': note})
        print(f'{status}  {tid}  {title}  ({dur:.1f}s) {note}')
        ctx.close()
    b.close()
json.dump(RESULTS, open('tests/results.json', 'w'), indent=1)
print(f"\n{sum(r['status']=='PASS' for r in RESULTS)}/{len(RESULTS)} passed")
