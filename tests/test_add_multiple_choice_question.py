"""Acceptance tests for docs/specs/001-add-multiple-choice-question.md."""

import re

import pytest

from app import create_app
from app.db import get_db

URL = "/questions/multiple-choice/new"


@pytest.fixture
def app(tmp_path):
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.sqlite")})


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def examiner(client):
    client.get("/dev/login/examiner")
    return client


def token_of(response):
    return re.search(r'name="form_token" value="([^"]+)"', response.get_data(as_text=True)).group(1)


def submit(client, text="What is a no-lift?", options=("A", "B", "C"), correct="2", token=None, **extra):
    if token is None:
        token = token_of(client.get(URL))
    data = {"form_token": token, "question_text": text, "correct": correct, **extra}
    for i, option in enumerate(options, start=1):
        data[f"option_{i}"] = option
    return client.post(URL, data=data)


def rows(app, sql, *args):
    with app.app_context():
        return [tuple(r) for r in get_db().execute(sql, args).fetchall()]


def question_count(app):
    return rows(app, "SELECT count(*) FROM question")[0][0]


# SC-001 (FR-001, FR-002, FR-004, FR-005)
def test_valid_question_is_stored_with_confirmation(app, examiner):
    response = submit(examiner, text="Valid text", options=("One", "Two", "Three"), correct="2")

    assert response.status_code == 302
    assert rows(app, "SELECT type, text FROM question") == [("multiple-choice", "Valid text")]
    assert rows(
        app,
        "SELECT text, is_correct, position FROM answer_option ORDER BY position",
    ) == [("One", 0, 1), ("Two", 1, 2), ("Three", 0, 3)]

    page = examiner.get(response.headers["Location"]).get_data(as_text=True)
    assert "Question saved." in page
    assert 'name="question_text"' in page  # ready to add another


# SC-002 (FR-003)
def test_empty_option_is_rejected_and_highlighted(app, examiner):
    response = submit(examiner, options=("A", "B", ""))

    assert response.status_code == 400
    assert "Enter the text of option 3." in response.get_data(as_text=True)
    assert question_count(app) == 0


def test_empty_question_text_is_rejected(app, examiner):
    response = submit(examiner, text="")
    assert response.status_code == 400
    assert "Enter the question text." in response.get_data(as_text=True)
    assert question_count(app) == 0


# SC-003 (FR-002)
def test_no_correct_option_is_rejected(app, examiner):
    response = submit(examiner, correct="")
    assert response.status_code == 400
    assert "Mark exactly one option as correct." in response.get_data(as_text=True)
    assert question_count(app) == 0


@pytest.mark.parametrize("correct", ["0", "4", "abc", "-1"])
def test_out_of_range_correct_option_is_rejected(app, examiner, correct):
    assert submit(examiner, correct=correct).status_code == 400
    assert question_count(app) == 0


# SC-004 (FR-006)
@pytest.mark.parametrize("role", ["candidate", None])
def test_only_examiners_can_open_and_post(app, client, role):
    if role:
        client.get(f"/dev/login/{role}")
    assert client.get(URL).status_code == 403
    assert client.post(URL, data={"question_text": "x"}).status_code == 403
    assert question_count(app) == 0


def test_administrator_is_also_an_examiner(app, client):
    client.get("/dev/login/administrator")
    assert client.get(URL).status_code == 200


# SC-005 (FR-007)
def test_identical_options_are_rejected(app, examiner):
    response = submit(examiner, options=("Same", "Other", "Same"))
    assert response.status_code == 400
    assert "Options must be different" in response.get_data(as_text=True)
    assert question_count(app) == 0


# EC-1: limits
def test_question_text_over_limit_is_rejected(app, examiner):
    assert submit(examiner, text="x" * 501).status_code == 400
    assert question_count(app) == 0


def test_question_text_at_limit_is_accepted(app, examiner):
    assert submit(examiner, text="x" * 500).status_code == 302


def test_option_over_limit_is_rejected(app, examiner):
    response = submit(examiner, options=("A", "B", "x" * 201))
    assert response.status_code == 400
    assert "at most 200 characters" in response.get_data(as_text=True)


# EC-3: whitespace only counts as empty
def test_whitespace_only_text_is_rejected(app, examiner):
    assert submit(examiner, text="   ").status_code == 400
    assert submit(examiner, options=("A", "  ", "C")).status_code == 400
    assert question_count(app) == 0


# EC-2: double submit creates one question
def test_double_submit_creates_one_question(app, examiner):
    token = token_of(examiner.get(URL))
    first = submit(examiner, token=token)
    second = submit(examiner, token=token)

    assert first.status_code == 302 and second.status_code == 302
    assert question_count(app) == 1


# EC-4: input is kept after an error and the retry works
def test_input_is_kept_after_error_and_retry_succeeds(app, examiner):
    token = token_of(examiner.get(URL))
    failed = submit(examiner, text="Keep me", options=("A", "B", ""), token=token)
    page = failed.get_data(as_text=True)
    assert "Keep me" in page and 'value="A"' in page and 'value="B"' in page

    retry = submit(examiner, text="Keep me", options=("A", "B", "C"), token=token_of(failed))
    assert retry.status_code == 302
    assert question_count(app) == 1


# NFR-003: user text is escaped
def test_user_text_is_escaped(app, examiner):
    failed = submit(examiner, text="<script>alert(1)</script>", options=("A", "B", ""))
    page = failed.get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


# Domain rules enforced by the database as well
def test_database_rejects_a_fourth_option(app, examiner):
    submit(examiner)
    with app.app_context(), pytest.raises(Exception):
        db = get_db()
        qid = db.execute("SELECT id FROM question").fetchone()["id"]
        db.execute(
            "INSERT INTO answer_option (id, question_id, text, is_correct, position) VALUES ('x', ?, 'D', 0, 4)",
            (qid,),
        )
