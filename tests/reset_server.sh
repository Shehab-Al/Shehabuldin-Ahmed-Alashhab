#!/bin/bash
# Fresh PostgreSQL database + restart the Flask server (used before E2E runs)
pkill -f "python3 run.py" 2>/dev/null; sleep 1
su postgres -c "psql -q -c 'DROP DATABASE IF EXISTS aicms WITH (FORCE);' -c 'CREATE DATABASE aicms OWNER aicms;'" 2>/dev/null
cd /home/claude/aicms2/backend && (DATABASE_URL=postgresql://aicms:aicms@localhost/aicms SECRET_KEY=e2e-secret-key-0123456789abcdef0123456789abcdef nohup python3 run.py > /tmp/flask.log 2>&1 &)
for i in $(seq 1 30); do curl -sf localhost:5000/api/health >/dev/null && break; sleep 1; done; curl -s localhost:5000/api/health
