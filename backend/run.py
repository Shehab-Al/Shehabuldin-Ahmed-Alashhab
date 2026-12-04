"""Local development: python run.py  → http://localhost:5000
Uses SQLite (aicms.db) unless DATABASE_URL points to PostgreSQL."""
import os
from aicms.app import create_app

app = create_app()
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n  AI-CMS running at http://localhost:{port}\n  Database: {app.config['SQLALCHEMY_DATABASE_URI'].split('://')[0]}\n")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
