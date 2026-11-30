import os
import re
import uuid
from datetime import timedelta

import pytest

from app import clock, create_app
from app.auth import hash_password
from app.db import get_db

os.environ["SEED_DEFAULT_QUESTIONS"] = "0"  # tests start with an empty bank; seeding has its own tests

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


# --- Helpers for exam tests: data is created directly, bypassing the examiner UI ---------


@pytest.fixture
def add_mc(app, examiner):
    """add_mc("text", correct=2) -> question id; options are "<text> A/B/C"."""
    from app import qbank

    def make(text, correct=1):
        with app.app_context():
            return qbank.create_question(
                qbank.MULTIPLE_CHOICE, text, ([f"{text} A", f"{text} B", f"{text} C"], correct), examiner["id"]
            )

    return make


@pytest.fixture
def add_open(app, examiner):
    """add_open("text", "60, 65, 70+") -> question id."""
    from app import qbank
    from app.series import parse_series

    def make(text, series):
        entries, error = parse_series(series)
        assert error is None
        with app.app_context():
            return qbank.create_question(qbank.OPEN, text, entries, examiner["id"])

    return make


@pytest.fixture
def make_invite(app, examiner):
    def make(token=None, name="Jan de Vries", email=None, status="invited"):
        token = token or "tok-" + uuid.uuid4().hex
        email = email or f"{uuid.uuid4().hex[:8]}@example.com"
        with app.app_context():
            get_db().execute(
                """INSERT INTO invite (id, candidate_name, candidate_email, token, status, created_by, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (str(uuid.uuid4()), name, email, token, status, examiner["id"], clock.iso()),
            )
        return token

    return make


def option_ids(app, question_id, version=1):
    with app.app_context():
        return {
            row["text"]: row["id"]
            for row in get_db().execute(
                "SELECT id, text FROM mc_option WHERE question_id = ? AND version = ?", (question_id, version)
            )
        }
