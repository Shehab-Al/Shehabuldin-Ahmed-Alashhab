import os
import tempfile
import pytest

# Each test session runs against a fresh database: SQLite by default, or PostgreSQL when TEST_DATABASE_URL is set.
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256-0001"
os.environ["DEMO_MODE"] = "true"

from aicms.app import create_app  # noqa: E402
from aicms.models import db  # noqa: E402


@pytest.fixture(scope="session")
def app():
    a = create_app()
    if os.environ.get("TEST_DATABASE_URL"):
        with a.app_context():
            db.drop_all(); db.create_all()
            from aicms import seed
            from aicms.app import _bootstrap_model
            seed.seed_all(); _bootstrap_model()
    return a


@pytest.fixture()
def client(app):
    return app.test_client()


def _login(client, email, password="demo123"):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    j = r.get_json()
    if j.get("otpRequired"):
        j = client.post("/api/auth/verify-otp", json={"challenge": j["challenge"], "code": j["demoCode"]}).get_json()
    return {"Authorization": "Bearer " + j["token"]}


@pytest.fixture()
def member(client):
    return _login(client, "s.ahmed@codex.my")


@pytest.fixture()
def member2(client):
    return _login(client, "siew.lee@gmail.com")


@pytest.fixture()
def staff(client):
    return _login(client, "husna@codex.my")


@pytest.fixture()
def admin(client):
    return _login(client, "rushdi@codex.my")
