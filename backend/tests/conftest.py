"""Test setup: runs only against TEST_DATABASE_URL, never the main database."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

if not settings.test_database_url:
    pytest.exit("TEST_DATABASE_URL is not set; refusing to run tests.", returncode=2)
if settings.test_database_url == settings.database_url:
    pytest.exit("TEST_DATABASE_URL equals DATABASE_URL; refusing to run tests on the main database.", returncode=2)

# Point everything that reads settings.database_url (alembic env.py, app.core.db) at the test DB,
# before app.core.db is imported, so no code path can touch the main database.
settings.database_url = settings.test_database_url

from app.core.db import get_db  # noqa: E402
from app.main import app  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]

test_engine = create_engine(settings.test_database_url, pool_pre_ping=True)
TestSession = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


def _override_get_db():
    with TestSession() as db:
        yield db


@pytest.fixture(scope="session", autouse=True)
def _migrate():
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(cfg, "head")
    app.dependency_overrides[get_db] = _override_get_db
    yield
    app.dependency_overrides.clear()
    test_engine.dispose()


@pytest.fixture(autouse=True)
def _clean_tables():
    with test_engine.begin() as conn:
        conn.execute(text("TRUNCATE users, study_groups, memberships RESTART IDENTITY CASCADE"))


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_user(client):
    """Register + login; returns auth headers."""

    def _make(name: str = "Alice", password: str = "s3cret-pass") -> dict:
        email = f"{name.lower()}@example.com"
        r = client.post("/api/auth/register", json={"email": email, "password": password, "display_name": name})
        assert r.status_code == 201, r.text
        r = client.post("/api/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    return _make


@pytest.fixture
def make_group(client):
    def _make(headers: dict, capacity: int = 5, subject: str = "Mathematics") -> dict:
        body = {"title": "Calculus prep", "subject": subject, "description": "Weekly.", "capacity": capacity}
        r = client.post("/api/groups", json=body, headers=headers)
        assert r.status_code == 201, r.text
        return r.json()

    return _make
