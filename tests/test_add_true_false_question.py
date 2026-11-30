"""Acceptance tests for docs/specs/008-add-true-false-question.md (plus true/false in specs 003, 005, 006)."""

import re

import pytest

from conftest import option_ids

URL = "/questions/true-false/new"


@pytest.fixture
def client(examiner_client):
    return examiner_client


def token_of(response):
    return re.search(r'name="form_token" value="([^"]+)"', response.get_data(as_text=True)).group(1)


def submit(client, text="Hooking is permitted in the Snatch.", correct="false", token=None):
    token = token or token_of(client.get(URL))
    return client.post(URL, data={"form_token": token, "question_text": text, "correct": correct})


@pytest.fixture
def add_tf(app, examiner):
    from app import qbank

    def make(text, correct):
        with app.app_context():
            return qbank.create_question(qbank.TRUE_FALSE, text, correct, examiner["id"])

    return make


def tf_rows(query):
    return query(
        """SELECT q.type, v.text, o.text, o.is_correct, o.position FROM question q
           JOIN question_version v ON v.question_id = q.id
           JOIN mc_option o ON o.question_id = q.id AND o.version = v.version ORDER BY o.position"""
    )


# SC-001 (FR-001, FR-002, FR-004)
def test_true_false_question_is_stored_with_two_fixed_options(client, query):
    response = submit(client, text="Statement A", correct="false")
    assert response.status_code == 302
    assert tf_rows(query) == [
        ("true-false", "Statement A", "True", 0, 1),
        ("true-false", "Statement A", "False", 1, 2),
    ]
    page = client.get(response.headers["Location"]).get_data(as_text=True)
    assert "Question saved." in page and 'name="question_text"' in page


def test_a_true_statement_marks_true_as_correct(client, query):
    submit(client, correct="true")
    assert [(r[2], r[3]) for r in tf_rows(query)] == [("True", 1), ("False", 0)]


# SC-002, SC-003 (FR-003)
def test_empty_statement_and_missing_answer_are_rejected(client, query):
    assert "Enter the question text." in submit(client, text="  ").get_data(as_text=True)
    missing = submit(client, correct="")
    assert missing.status_code == 400 and "Mark the statement as true or false." in missing.get_data(as_text=True)
    assert submit(client, correct="maybe").status_code == 400
    assert query("SELECT count(*) FROM question") == [(0,)]


def test_statement_over_limit_is_rejected(client):
    assert submit(client, text="x" * 501).status_code == 400
    assert submit(client, text="x" * 500).status_code == 302


# SC-004 (FR-005)
def test_only_examiners_can_add_true_false_questions(app, query):
    anonymous = app.test_client()
    assert anonymous.get(URL).status_code == 302
    assert anonymous.post(URL, data={"question_text": "x", "correct": "true"}).status_code == 302
    assert query("SELECT count(*) FROM question") == [(0,)]


# EC: double submit and kept input
def test_double_submit_creates_one_question(client, query):
    token = token_of(client.get(URL))
    submit(client, token=token)
    submit(client, token=token)
    assert query("SELECT count(*) FROM question") == [(1,)]


def test_input_is_kept_after_an_error(client):
    page = submit(client, text="Keep me", correct="").get_data(as_text=True)
    assert "Keep me" in page


def test_question_list_shows_the_type(client):
    submit(client, text="Listed statement")
    page = client.get("/questions").get_data(as_text=True)
    assert "Listed statement" in page and "true/false" in page and "Add true/false question" in page


# Editing (spec 003 applies to every type)
def edit_hidden(client, qid):
    page = client.get(f"/questions/{qid}/edit").get_data(as_text=True)
    return {
        "form_token": re.search(r'name="form_token" value="([^"]+)"', page).group(1),
        "base_version": re.search(r'name="base_version" value="([^"]+)"', page).group(1),
    }, page


def test_editing_changes_the_correct_answer_as_a_new_version(client, add_tf, query):
    qid = add_tf("Original statement", True)
    hidden, page = edit_hidden(client, qid)
    assert "Original statement" in page and re.search(r'value="true"\s+checked', page)

    assert client.post(f"/questions/{qid}/edit", data={**hidden, "question_text": "Original statement", "correct": "false"}).status_code == 302
    assert query("SELECT current_version FROM question") == [(2,)]
    assert query("SELECT is_correct FROM mc_option WHERE question_id = ? AND version = 1 ORDER BY position", qid) == [(1,), (0,)]
    assert query("SELECT is_correct FROM mc_option WHERE question_id = ? AND version = 2 ORDER BY position", qid) == [(0,), (1,)]


def test_saving_a_true_false_question_unchanged_makes_no_version(client, add_tf, query):
    qid = add_tf("Same statement", True)
    hidden, _ = edit_hidden(client, qid)
    client.post(f"/questions/{qid}/edit", data={**hidden, "question_text": "Same statement", "correct": "true"})
    assert query("SELECT current_version FROM question") == [(1,)]


# Taking the exam (spec 005) and scoring (spec 006)
def take(app, token, picks):
    candidate = app.test_client()
    candidate.post(f"/exam/{token}/start")
    from app.db import get_db

    with app.app_context():
        rows = get_db().execute(
            """SELECT aq.question_id, aq.position FROM attempt_question aq JOIN exam_attempt a ON a.id = aq.attempt_id
               JOIN invite i ON i.id = a.invite_id WHERE i.token = ?""",
            (token,),
        ).fetchall()
    for row in rows:
        choice = picks.get(row["question_id"])
        if choice is not None:
            answer = option_ids(app, row["question_id"])[choice]
            assert candidate.post(f"/exam/{token}/answers/{row['position']}", data={"answer": answer}).status_code == 200
    return candidate


def test_candidate_sees_true_and_false_in_a_fixed_order(app, add_tf, make_invite):
    add_tf("Fixed order statement", True)
    seen = set()
    for n in range(6):
        token = make_invite(token=f"t{n}")
        candidate = app.test_client()
        candidate.post(f"/exam/{token}/start")
        page = candidate.get(f"/exam/{token}/q/1").get_data(as_text=True)
        assert "Choose true or false" in page
        seen.add(page.index("True") < page.index("False"))
    assert seen == {True}  # never shuffled


def test_true_false_answers_are_scored_one_or_zero(app, add_tf, make_invite, query):
    right, wrong, blank = add_tf("Right one", True), add_tf("Wrong one", False), add_tf("Blank one", True)
    token = make_invite(token="exam")
    candidate = take(app, token, {right: "True", wrong: "True"})  # wrong: the statement is false
    candidate.post(f"/exam/{token}/submit")

    scored = dict(query(
        "SELECT aq.question_id, s.automatic_score FROM question_score s JOIN attempt_question aq ON aq.id = s.attempt_question_id"
    ))
    assert scored == {right: 1, wrong: 0, blank: 0}
    assert query("SELECT DISTINCT max_score FROM question_score") == [(1,)]


def test_review_shows_the_candidates_answer_and_the_correct_one(app, examiner_client, add_tf, make_invite, query):
    qid = add_tf("Review statement", False)
    token = make_invite(token="rev")
    take(app, token, {qid: "True"}).post(f"/exam/{token}/submit")
    aid = query("SELECT id FROM exam_attempt")[0][0]
    page = examiner_client.get(f"/results/{aid}").get_data(as_text=True)
    assert "Review statement" in page and "Candidate's answer" in page
    assert re.search(r"Candidate's answer</th><td>True", page) and re.search(r"Correct answer</th><td>False", page)


def test_true_false_correct_answer_is_not_sent_to_the_candidate(app, add_tf, make_invite):
    add_tf("Secret statement", True)
    token = make_invite(token="sec")
    candidate = app.test_client()
    candidate.post(f"/exam/{token}/start")
    page = candidate.get(f"/exam/{token}/q/1").get_data(as_text=True)
    assert "is_correct" not in page and "correct_value" not in page


# Deleting works like any other question (spec 003)
def test_true_false_questions_can_be_deleted(client, add_tf):
    qid = add_tf("Delete me", True)
    assert client.post(f"/questions/{qid}/delete").status_code == 302
    assert "Delete me" not in client.get("/questions").get_data(as_text=True)


# Database: the type is allowed, options are limited to two for true/false by construction
def test_database_accepts_the_type_and_rejects_unknown_ones(app, add_tf):
    import sqlite3

    from app.db import get_db

    add_tf("ok", True)
    with app.app_context(), pytest.raises(sqlite3.IntegrityError):
        get_db().execute(
            "INSERT INTO question (id, type, current_version, created_at, created_by) VALUES ('x', 'essay', 1, 'now', 'y')"
        )
