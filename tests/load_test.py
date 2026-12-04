"""Concurrency test: N virtual members log in, then loop: dashboard refresh, AI classification preview, chatbot message, complaint list.
Reports per-endpoint latency percentiles and error rate (SRS NFR 2.1–2.4)."""
import sys, time, threading, random, statistics, json, requests
BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:5000'
USERS, DURATION = int(sys.argv[2]) if len(sys.argv) > 2 else 50, int(sys.argv[3]) if len(sys.argv) > 3 else 60
emails = ['s.ahmed@codex.my', 'siew.lee@gmail.com', 'n.husna@gmail.com', 'r.tan@yahoo.com', 'm.faiz@gmail.com', 'l.wong@gmail.com', 'z.aminah@gmail.com', 'k.devi@gmail.com']
lat, errs, codes, lock = {}, {}, {}, threading.Lock()
msgs = ['what is the status of my complaint', 'bila polisi motor saya tamat', 'am i eligible for a discount', 'saya nak cakap dengan staf', 'hello']
def rec(name, t, ok):
    with lock:
        lat.setdefault(name, []).append(t)
        if not ok: errs[name] = errs.get(name, 0) + 1
def call(s, name, method, path, **kw):
    t0 = time.time()
    try:
        r = s.request(method, BASE + path, timeout=30, **kw); ok = r.status_code < 400
        if not ok:
            with lock: codes[f'{name} HTTP {r.status_code}'] = codes.get(f'{name} HTTP {r.status_code}', 0) + 1
    except Exception as e:
        r, ok = None, False
        with lock: codes[f'{name} {type(e).__name__}'] = codes.get(f'{name} {type(e).__name__}', 0) + 1
    rec(name, time.time() - t0, ok); return r
def user(i):
    s = requests.Session()
    r = call(s, 'login', 'POST', '/api/auth/login', json={'email': emails[i % len(emails)], 'password': 'demo123'})
    if not r or r.status_code != 200: return
    s.headers['Authorization'] = 'Bearer ' + r.json()['token']
    end = time.time() + DURATION; sid = None
    while time.time() < end:
        call(s, 'bootstrap (dashboard)', 'GET', '/api/bootstrap')
        call(s, 'classify (AI)', 'POST', '/api/classify', json={'subject': 'Premium issue', 'description': random.choice(['charged twice for premium', 'cannot log in to the app', 'claim still pending with etiqa'])})
        r = call(s, 'chat (AI)', 'POST', '/api/chat', json={'message': random.choice(msgs), 'sessionId': sid})
        if r is not None and r.ok: sid = r.json()['sessionId']
        time.sleep(random.uniform(1, 3))  # think time
threads = [threading.Thread(target=user, args=(i,)) for i in range(USERS)]
t0 = time.time()
for i, th in enumerate(threads): th.start(); time.sleep(0.05)
for th in threads: th.join()
total = sum(len(v) for v in lat.values()); el = time.time() - t0
out = {'error_kinds': codes, 'users': USERS, 'seconds': round(el, 1), 'requests': total, 'throughput_rps': round(total / el, 1), 'errors': sum(errs.values()), 'endpoints': {}}
for k, v in lat.items():
    v = sorted(v); q = lambda p: v[min(len(v) - 1, int(p * len(v)))]
    out['endpoints'][k] = {'n': len(v), 'p50_ms': round(q(.5) * 1000), 'p95_ms': round(q(.95) * 1000), 'max_ms': round(v[-1] * 1000), 'errors': errs.get(k, 0)}
print(json.dumps(out, indent=1)); json.dump(out, open('/home/claude/aicms2/tests/load_results.json', 'w'), indent=1)
