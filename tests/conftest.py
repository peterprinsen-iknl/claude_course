import re
import uuid
from datetime import timedelta

import pytest

from app import clock, create_app
from app.auth import hash_password
from app.db import get_db

PASSWORD = "correct horse battery"


@pytest.fixture
def app(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test",
            "DATABASE": str(tmp_path / "test.sqlite"),
            "CSRF_ENABLED": False,
            "PASSWORD_HASH_METHOD": "pbkdf2:sha256:1000",  # fast hashes for tests
            "BASE_URL": "http://exam.test",
        }
    )
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def outbox(app):
    return app.extensions["outbox"]


class FakeClock:
    def __init__(self, monkeypatch):
        self.offset = timedelta()
        self._real = clock.now
        monkeypatch.setattr(clock, "now", lambda: self._real() + self.offset)

    def advance(self, **kwargs):
        self.offset += timedelta(**kwargs)


@pytest.fixture
def fake_clock(monkeypatch):
    return FakeClock(monkeypatch)


@pytest.fixture
def make_examiner(app):
    def make(name="Anna Examiner", email=None, role="examiner", status="active", password=PASSWORD):
        email = email or f"{uuid.uuid4().hex[:8]}@example.com"
        examiner_id = str(uuid.uuid4())
        with app.app_context():
            get_db().execute(
                """INSERT INTO examiner (id, name, email, role, status, password_hash, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    examiner_id,
                    name,
                    email,
                    role,
                    status,
                    hash_password(password) if status == "active" else None,
                    clock.iso(),
                ),
            )
        return {"id": examiner_id, "name": name, "email": email, "password": password, "role": role}

    return make


def log_in(client, examiner):
    response = client.post("/login", data={"email": examiner["email"], "password": examiner["password"]})
    assert response.status_code == 302, response.get_data(as_text=True)
    return client


@pytest.fixture
def examiner(make_examiner):
    return make_examiner(name="Anna Examiner", email="anna@example.com")


@pytest.fixture
def admin(make_examiner):
    return make_examiner(name="Ada Admin", email="ada@example.com", role="administrator")


@pytest.fixture
def examiner_client(app, examiner):
    return log_in(app.test_client(), examiner)


@pytest.fixture
def admin_client(app, admin):
    return log_in(app.test_client(), admin)


@pytest.fixture
def query(app):
    def run(sql, *args):
        with app.app_context():
            return [tuple(row) for row in get_db().execute(sql, args).fetchall()]

    return run


def link_in(message):
    """The first http link in an email."""
    return re.search(r"https?://\S+", message.get_content()).group(0)


def path_of(url):
    return re.sub(r"^https?://[^/]+", "", url)
