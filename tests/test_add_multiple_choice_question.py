"""Acceptance tests for docs/specs/001-add-multiple-choice-question.md."""

import re

import pytest

from app.db import get_db

URL = "/questions/multiple-choice/new"


@pytest.fixture
def client(examiner_client):
    return examiner_client


def token_of(response):
    return re.search(r'name="form_token" value="([^"]+)"', response.get_data(as_text=True)).group(1)


def submit(client, text="What is a no-lift?", options=("A", "B", "C"), correct="2", token=None, **extra):
    if token is None:
        token = token_of(client.get(URL))
    data = {"form_token": token, "question_text": text, "correct": correct, **extra}
    for i, option in enumerate(options, start=1):
        data[f"option_{i}"] = option
    return client.post(URL, data=data)


@pytest.fixture
def question_count(query):
    return lambda: query("SELECT count(*) FROM question")[0][0]


# SC-001 (FR-001, FR-002, FR-004, FR-005)
def test_valid_question_is_stored_with_confirmation(client, query):
    response = submit(client, text="Valid text", options=("One", "Two", "Three"), correct="2")

    assert response.status_code == 302
    assert query(
        "SELECT q.type, q.current_version, v.text FROM question q JOIN question_version v ON v.question_id = q.id"
    ) == [("multiple-choice", 1, "Valid text")]
    assert query("SELECT text, is_correct, position FROM mc_option ORDER BY position") == [
        ("One", 0, 1),
        ("Two", 1, 2),
        ("Three", 0, 3),
    ]

    page = client.get(response.headers["Location"]).get_data(as_text=True)
    assert "Question saved." in page
    assert 'name="question_text"' in page  # ready to add another


# SC-002 (FR-003)
def test_empty_option_is_rejected_and_highlighted(client, question_count):
    response = submit(client, options=("A", "B", ""))

    assert response.status_code == 400
    assert "Enter the text of option 3." in response.get_data(as_text=True)
    assert question_count() == 0


def test_empty_question_text_is_rejected(client, question_count):
    response = submit(client, text="")
    assert response.status_code == 400
    assert "Enter the question text." in response.get_data(as_text=True)
    assert question_count() == 0


# SC-003 (FR-002)
def test_no_correct_option_is_rejected(client, question_count):
    response = submit(client, correct="")
    assert response.status_code == 400
    assert "Mark exactly one option as correct." in response.get_data(as_text=True)
    assert question_count() == 0


@pytest.mark.parametrize("correct", ["0", "4", "abc", "-1"])
def test_out_of_range_correct_option_is_rejected(client, question_count, correct):
    assert submit(client, correct=correct).status_code == 400
    assert question_count() == 0


# SC-004 (FR-006): see test_examiner_login_and_accounts.py for the login redirect itself
def test_only_examiners_can_open_and_post(app, question_count):
    anonymous = app.test_client()
    assert anonymous.get(URL).status_code == 302
    assert anonymous.post(URL, data={"question_text": "x"}).status_code == 302
    assert question_count() == 0


def test_administrator_is_also_an_examiner(admin_client):
    assert admin_client.get(URL).status_code == 200


# SC-005 (FR-007)
def test_identical_options_are_rejected(client, question_count):
    response = submit(client, options=("Same", "Other", "Same"))
    assert response.status_code == 400
    assert "Options must be different" in response.get_data(as_text=True)
    assert question_count() == 0


# EC-1: limits
def test_question_text_over_limit_is_rejected(client, question_count):
    assert submit(client, text="x" * 501).status_code == 400
    assert question_count() == 0


def test_question_text_at_limit_is_accepted(client):
    assert submit(client, text="x" * 500).status_code == 302


def test_option_over_limit_is_rejected(client):
    response = submit(client, options=("A", "B", "x" * 401))
    assert response.status_code == 400
    assert "at most 400 characters" in response.get_data(as_text=True)


def test_option_at_limit_is_accepted(client):
    assert submit(client, options=("A", "B", "x" * 400)).status_code == 302


# EC-3: whitespace only counts as empty
def test_whitespace_only_text_is_rejected(client, question_count):
    assert submit(client, text="   ").status_code == 400
    assert submit(client, options=("A", "  ", "C")).status_code == 400
    assert question_count() == 0


# EC-2: double submit creates one question
def test_double_submit_creates_one_question(client, question_count):
    token = token_of(client.get(URL))
    first = submit(client, token=token)
    second = submit(client, token=token)

    assert first.status_code == 302 and second.status_code == 302
    assert question_count() == 1


# EC-4: input is kept after an error and the retry works
def test_input_is_kept_after_error_and_retry_succeeds(client, question_count):
    token = token_of(client.get(URL))
    failed = submit(client, text="Keep me", options=("A", "B", ""), token=token)
    page = failed.get_data(as_text=True)
    assert "Keep me" in page and 'value="A"' in page and 'value="B"' in page

    retry = submit(client, text="Keep me", options=("A", "B", "C"), token=token_of(failed))
    assert retry.status_code == 302
    assert question_count() == 1


# NFR-003: user text is escaped
def test_user_text_is_escaped(client):
    failed = submit(client, text="<script>alert(1)</script>", options=("A", "B", ""))
    page = failed.get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


# Domain rules enforced by the database as well
def test_database_rejects_a_fourth_option(app, client):
    submit(client)
    with app.app_context(), pytest.raises(Exception):
        db = get_db()
        qid = db.execute("SELECT id FROM question").fetchone()["id"]
        db.execute(
            "INSERT INTO mc_option (id, question_id, version, text, is_correct, position) VALUES ('x', ?, 1, 'D', 0, 4)",
            (qid,),
        )
