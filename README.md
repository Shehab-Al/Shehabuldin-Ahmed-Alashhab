# AI-CMS — AI-Assisted Customer Management System

**Koperasi Pakar Digital Kedah Berhad (CODEX)** · Final Year Project · Shehabuldin Ahmed Alashhab (297124) · Supervisor: Dr. Mohd Rushdi Idrus

A bilingual (Bahasa Malaysia / English) web system for member complaints, Etiqa insurance services and an AI chatbot, built from the CODEX Figma wireframes and SRS v2.2.

| Layer | Technology |
|---|---|
| Front end | React 19 + Vite (single-page app, BM/EN, responsive) |
| Back end | Python 3.12, Flask 3 REST API, JWT sessions, bcrypt passwords, e-mail OTP for staff/admin |
| Database | PostgreSQL 16 (SQLite for quick local runs) via SQLAlchemy |
| AI | scikit-learn: TF-IDF + Logistic Regression complaint classifier (Naive Bayes baseline); retrieval-based bilingual chatbot |
| Hosting | One Render web service + Render PostgreSQL (`render.yaml`) |

---

## 1. Put it online for testers (no command line)

You need a free **GitHub** account and a free **Render** account (sign up at render.com *with GitHub*). No credit card.

**A. Upload the code to GitHub**
1. On github.com click **+ → New repository**. Name it `aicms`, choose **Public**, tick **Add a README**, click **Create repository**.
2. In the new repository click **Add file → Upload files**.
3. Open the unzipped `aicms-v2` folder on your computer, select **everything inside it** (`backend`, `frontend`, `render.yaml`, `README.md`, `.gitignore`…) and drag it into the browser. Wait until all files are listed.
4. Click **Commit changes**.

**B. Deploy on Render**
1. On dashboard.render.com click **New → Blueprint**.
2. Connect GitHub if asked, pick the `aicms` repository, click **Connect**.
3. Render reads `render.yaml` and shows **aicms** (web service) and **aicms-db** (PostgreSQL). Click **Apply** (or **Deploy Blueprint**).
4. Wait 5–8 minutes until the web service says **Live**. Your link looks like `https://aicms-xxxx.onrender.com`.
5. Open it: you should see the AI-CMS landing page. Sign in with the demo accounts below.

**Good to know (Render free plan)**
- The site **sleeps after 15 minutes without visitors**; the first visit after that takes about a minute. Open the link yourself a minute before a testing session.
- The free **database expires 30 days after creation** (14-day grace period). Export study results (Usability Study → Export CSV) and reports before then.
- Updating the code later: upload the changed files to GitHub again — Render redeploys automatically.

## 2. Run it on your own computer (Windows)

1. Install **Python 3.12** from python.org — tick **“Add python.exe to PATH”** in the installer.
2. In VS Code open the `backend` folder, then **Terminal → New Terminal** and run:
   ```
   pip install -r requirements.txt
   python run.py
   ```
3. Open **http://localhost:5000**. Data is saved in `backend/aicms.db` (SQLite). To use PostgreSQL instead set `DATABASE_URL=postgresql://user:pass@localhost/aicms` before `python run.py`.

The built front end is already inside `backend/static`, so Node.js is **not** needed to run the system. To change the front end: `cd frontend`, `npm install`, `npm run dev` (http://localhost:5173, talks to the Flask server on :5000), then `npm run build` to update `backend/static`.

## 3. Demo accounts (password `demo123`)

| Role | E-mail | Notes |
|---|---|---|
| Member | `s.ahmed@codex.my` | complaints, insurance, chatbot, notifications |
| CODEX staff | `husna@codex.my` | 6-digit OTP is shown on screen in demo mode |
| Administrator | `rushdi@codex.my` | dashboards, AI performance & retraining, users, audit |

Usability-study participants use the link **`/#/study`** — each gets a private practice account with identical starting data.

## 4. Testing

| Suite | Command | Result |
|---|---|---|
| API tests (pytest, 58) | `cd backend && python -m pytest tests -q` | 58/58 pass (SQLite and PostgreSQL) |
| End-to-end browser tests (Playwright, 36) | `python tests/e2e.py http://localhost:5000/` | 36/36 pass |
| Load test (50 & 100 concurrent users) | `python tests/load_test.py http://localhost:5000 50 60` | 0 errors; see `tests/load_results_*.json` |
| AI evaluation | Admin → AI Model Performance | classifier macro-F1 0.909, chatbot intent accuracy 89.6% |

## 5. Configuration (environment variables)

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection string | SQLite file `backend/aicms.db` |
| `SECRET_KEY` | signs login tokens (set a long random value in production) | dev value |
| `DEMO_MODE` | `true` shows OTP codes on screen and keeps e-mails in the Outbox | `true` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM` | deliver real e-mail | not set (Outbox only) |
| `WEB_CONCURRENCY`, `THREADS` | server workers / threads | 2 / 8 |

## 6. Project structure

```
backend/
  aicms/app.py          REST API (auth, complaints, insurance, chat, admin, study, uploads)
  aicms/models.py       database schema (17 tables)
  aicms/seed.py         demo data
  aicms/ai/             text pre-processing, classifier, chatbot, datasets
  tests/                pytest API suite
  static/               built React front end
  wsgi.py, run.py, gunicorn.conf.py, requirements.txt
frontend/src/           React source (pages/, components/, store.jsx = API client, bm.js = translations)
tests/                  e2e.py, load_test.py, results
render.yaml             one-click deployment
```
