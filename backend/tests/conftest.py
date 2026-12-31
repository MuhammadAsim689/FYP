import os
import sys
import tempfile
from pathlib import Path

# Must be set before `app` is imported so the tests never touch the real database.
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp, 'test.db').as_posix()}"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["RISK_THRESHOLD"] = "0.5"  # the tests assume the default; a real .env may use another value
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

import seed
from app.database import Base, engine
from app.main import app


@pytest.fixture(scope="session")
def client():
    Base.metadata.create_all(engine)
    seed.main(reset=False)
    with TestClient(app) as c:  # runs the lifespan, i.e. loads the model
        yield c


def _login(client, email, password):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['token']}"}


@pytest.fixture(scope="session")
def admin(client):
    return _login(client, "admin@demo.com", "admin123")


@pytest.fixture(scope="session")
def teacher1(client):
    return _login(client, "teacher@demo.com", "teacher123")


@pytest.fixture(scope="session")
def teacher2(client):
    return _login(client, "teacher2@demo.com", "teacher123")


@pytest.fixture(scope="session")
def student(client):
    return _login(client, "student@gmail.com", "student123")

