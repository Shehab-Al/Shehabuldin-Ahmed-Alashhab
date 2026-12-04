import json, sys, requests
from playwright.sync_api import sync_playwright
BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:5000/'
def token(email):
    r = requests.post(BASE + 'api/auth/login', json={'email': email, 'password': 'demo123'}).json()
    if r.get('otpRequired'):
        r = requests.post(BASE + 'api/auth/verify-otp', json={'challenge': r['challenge'], 'code': r['demoCode']}).json()
    return r['token']
routes = {'s.ahmed@codex.my': ['/member', '/member/complaints/new', '/member/complaints', '/member/complaints/CMP-1039', '/member/complaints/CMP-0968', '/member/chatbot', '/member/insurance/new', '/member/insurance', '/member/insurance/products', '/member/notifications', '/member/profile'],
          'husna@codex.my': ['/staff', '/staff/complaints', '/staff/complaints/CMP-1039', '/staff/insurance', '/staff/insurance/INS-0287', '/staff/escalations', '/staff/chatlogs', '/staff/study'],
          'rushdi@codex.my': ['/admin', '/admin/complaints', '/admin/categories', '/admin/knowledge', '/admin/users', '/admin/notifications', '/admin/outbox', '/admin/ai', '/admin/audit', '/admin/study', '/admin/complaint/CMP-1039']}
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    for email, rs in routes.items():
        tok = token(email)
        ctx = b.new_context(viewport={'width': 1280, 'height': 800}); pg = ctx.new_page()
        pg.on('pageerror', lambda e, em=email: errs.append((em, 'pageerror', str(e)[:300])))
        pg.on('console', lambda m, em=email: m.type == 'error' and 'ERR_TUNNEL' not in m.text and errs.append((em, 'console', m.text[:300])))
        pg.goto(BASE + '#/login'); pg.evaluate(f"sessionStorage.setItem('aicms.token','{tok}')"); pg.reload(); pg.wait_for_timeout(800)
        for r in rs:
            pg.goto(BASE + '#' + r); pg.wait_for_timeout(900)
            name = r.strip('/').replace('/', '_') or 'root'
            pg.screenshot(path=f'/home/claude/aicms2/shots/{name}.png')
            h1 = pg.locator('h1,h2').first.inner_text() if pg.locator('h1,h2').count() else '??'
            print(email.split('@')[0], r, '->', h1[:60])
        ctx.close()
    for r in ['/', '/login', '/register', '/study']:
        ctx = b.new_context(viewport={'width': 1280, 'height': 800}); pg = ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(('anon', 'pageerror', str(e)[:300])))
        pg.goto(BASE + '#' + r); pg.wait_for_timeout(700); pg.screenshot(path=f'/home/claude/aicms2/shots/anon_{r.strip("/") or "landing"}.png', full_page=(r == '/'))
        print('anon', r, '->', pg.locator('h1').first.inner_text()[:60]); ctx.close()
print('ERRORS', json.dumps(errs, indent=1)[:4000])
