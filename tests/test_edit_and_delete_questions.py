"""Acceptance tests for docs/specs/003-edit-and-delete-questions.md."""

import re

import pytest

from conftest import option_ids


@pytest.fixture
def client(examiner_client):
    return examiner_client


def versions(query, question_id):
    return query("SELECT version, text FROM question_version WHERE question_id = ? ORDER BY version", question_id)


def current_version(query, question_id):
    return query("SELECT current_version FROM question WHERE id = ?", question_id)[0][0]


def edit_form(client, question_id):
    """Open the edit page; returns the hidden fields the browser would send back."""
    page = client.get(f"/questions/{question_id}/edit").get_data(as_text=True)
    return {
        "form_token": re.search(r'name="form_token" value="([^"]+)"', page).group(1),
        "base_version": re.search(r'name="base_version" value="([^"]+)"', page).group(1),
    }


def edit_mc(client, question_id, text="Edited text", options=("New A", "New B", "New C"), correct="1", hidden=None):
    hidden = hidden or edit_form(client, question_id)
    data = {**hidden, "question_text": text, "correct": correct}
    for i, option in enumerate(options, start=1):
        data[f"option_{i}"] = option
    return client.post(f"/questions/{question_id}/edit", data=data)


def edit_open(client, question_id, text="Edited open", series="1, 2", hidden=None):
    hidden = hidden or edit_form(client, question_id)
    return client.post(f"/questions/{question_id}/edit", data={**hidden, "question_text": text, "series": series})


def take_exam(app, token, picks, submit=True):
    """picks: {question_id: "A"/"B"/"C" for multiple-choice, or a series string for open questions}."""
    from app.db import get_db

    candidate = app.test_client()
    candidate.post(f"/exam/{token}/start")
    with app.app_context():
        rows = get_db().execute(
            """SELECT aq.question_id, aq.position, aq.question_version, q.type FROM attempt_question aq
               JOIN question q ON q.id = aq.question_id JOIN exam_attempt a ON a.id = aq.attempt_id
               JOIN invite i ON i.id = a.invite_id WHERE i.token = ?""",
            (token,),
        ).fetchall()
        texts = {
            r["question_id"]: get_db().execute(
                "SELECT text FROM question_version WHERE question_id = ? AND version = ?",
                (r["question_id"], r["question_version"]),
            ).fetchone()[0]
            for r in rows
        }
    for row in rows:
        pick = picks.get(row["question_id"])
        if pick is None:
            continue
        if row["type"] == "open-number-series":
            data = {"series": pick}
        else:
            data = {"answer": option_ids(app, row["question_id"], row["question_version"])[f"{texts[row['question_id']]} {pick}"]}
        assert candidate.post(f"/exam/{token}/answers/{row['position']}", data=data).status_code == 200
    if submit:
        candidate.post(f"/exam/{token}/submit")
    return candidate


@pytest.fixture
def mc(add_mc):
    return add_mc("Original choice", correct=1)  # options "Original choice A/B/C", A is correct


@pytest.fixture
def open_question(add_open):
    return add_open("Original open", "10, 20+")


# SC-001 (FR-001)
def test_editing_saves_a_new_version_shown_in_the_bank(client, mc, query):
    assert edit_mc(client, mc).status_code == 302
    assert current_version(query, mc) == 2
    assert versions(query, mc) == [(1, "Original choice"), (2, "Edited text")]
    assert "Edited text" in client.get("/questions").get_data(as_text=True)
    assert "Original choice" not in client.get("/questions").get_data(as_text=True)


def test_old_versions_stay_untouched(client, mc, query):
    edit_mc(client, mc, options=("X", "Y", "Z"), correct="3")
    assert query("SELECT text, is_correct FROM mc_option WHERE question_id = ? AND version = 1 ORDER BY position", mc) == [
        ("Original choice A", 1), ("Original choice B", 0), ("Original choice C", 0)
    ]
    assert query("SELECT text, is_correct FROM mc_option WHERE question_id = ? AND version = 2 ORDER BY position", mc) == [
        ("X", 0), ("Y", 0), ("Z", 1)
    ]


def test_editing_an_open_question_changes_its_series(client, open_question, query):
    assert edit_open(client, open_question, series="5, 6+, 7").status_code == 302
    assert query("SELECT number, has_plus FROM series_entry WHERE question_id = ? AND version = 2 ORDER BY position", open_question) == [
        (5, 0), (6, 1), (7, 0)
    ]
    assert query("SELECT number, has_plus FROM series_entry WHERE question_id = ? AND version = 1 ORDER BY position", open_question) == [
        (10, 0), (20, 1)
    ]


def test_edit_page_is_prefilled(client, mc, open_question):
    page = client.get(f"/questions/{mc}/edit").get_data(as_text=True)
    assert "Original choice" in page and 'value="Original choice B"' in page
    assert re.search(r'value="1"\s+id="correct_1"[^>]*checked|id="correct_1"[^>]*checked', page)
    assert 'value="10, 20+"' in client.get(f"/questions/{open_question}/edit").get_data(as_text=True)


# SC-002 (FR-001)
@pytest.mark.parametrize(
    "kwargs, fragment",
    [
        ({"text": ""}, "Enter the question text."),
        ({"options": ("a", "", "c")}, "Enter the text of option 2."),
        ({"options": ("a", "a", "c")}, "Options must be different"),
        ({"correct": ""}, "Mark exactly one option as correct."),
        ({"text": "x" * 501}, "at most 500 characters"),
    ],
)
def test_invalid_edits_are_rejected_and_nothing_changes(client, mc, query, kwargs, fragment):
    response = edit_mc(client, mc, **kwargs)
    assert response.status_code == 400
    assert fragment in response.get_data(as_text=True)
    assert current_version(query, mc) == 1 and len(versions(query, mc)) == 1


def test_invalid_open_edit_is_rejected(client, open_question, query):
    response = edit_open(client, open_question, series="1, x")
    assert response.status_code == 400 and "is not valid" in response.get_data(as_text=True)
    assert current_version(query, open_question) == 1


# SC-003 (FR-002)
def test_the_type_cannot_be_changed(client, mc, open_question, query):
    page = client.get(f"/questions/{mc}/edit").get_data(as_text=True)
    assert 'name="series"' not in page and 'name="kind"' not in page and 'name="type"' not in page

    # A forged request cannot turn it into an open question either.
    hidden = edit_form(client, mc)
    client.post(f"/questions/{mc}/edit", data={**hidden, "question_text": "T", "series": "1, 2", "kind": "open", "type": "open-number-series",
                                               "option_1": "a", "option_2": "b", "option_3": "c", "correct": "1"})
    assert query("SELECT type FROM question WHERE id = ?", mc) == [("multiple-choice",)]
    assert query("SELECT count(*) FROM series_entry WHERE question_id = ?", mc) == [(0,)]
    assert 'name="option_1"' not in client.get(f"/questions/{open_question}/edit").get_data(as_text=True)


# SC-004 (FR-003, FR-005)
def test_answered_question_keeps_its_old_version_and_score(app, client, mc, make_invite, query):
    token = make_invite(token="first")
    take_exam(app, token, {mc: "A"})  # correct under version 1
    assert query("SELECT automatic_score FROM question_score") == [(1,)]

    edit_mc(client, mc, text="Changed question", options=("P", "Q", "R"), correct="2")  # version 2: Q is correct

    assert query("SELECT automatic_score, override_score FROM question_score") == [(1, None)]
    attempt = query("SELECT id FROM exam_attempt")[0][0]
    review = client.get(f"/results/{attempt}").get_data(as_text=True)
    assert "Original choice" in review and "Changed question" not in review
    assert "1 of 1" in review

    second = make_invite(token="second")
    take_exam(app, second, {}, submit=False)
    assert query("SELECT question_version FROM attempt_question aq JOIN exam_attempt a ON a.id = aq.attempt_id JOIN invite i ON i.id = a.invite_id WHERE i.token = 'second'") == [(2,)]
    assert "Changed question" in app.test_client().get("/exam/second/q/1").get_data(as_text=True)


# SC-005 (FR-004)
def test_deleting_removes_the_question_from_bank_and_new_exams(app, client, mc, add_mc, make_invite, query):
    other = add_mc("Stays in the bank", correct=1)
    confirm = client.get(f"/questions/{mc}/delete")
    assert "Original choice" in confirm.get_data(as_text=True)

    assert client.post(f"/questions/{mc}/delete").status_code == 302
    page = client.get("/questions").get_data(as_text=True)
    assert "Original choice" not in page and "Stays in the bank" in page

    take_exam(app, make_invite(token="late"), {}, submit=False)
    assert query("SELECT question_id FROM attempt_question") == [(other,)]


# SC-006 (FR-004)
def test_cancelling_the_delete_confirmation_keeps_the_question(client, mc):
    client.get(f"/questions/{mc}/delete")  # the confirmation page; cancel = do not post
    assert "Original choice" in client.get("/questions").get_data(as_text=True)


# SC-007 (FR-005)
def test_deleted_question_keeps_answers_and_scores(app, client, mc, make_invite, query):
    take_exam(app, make_invite(token="done"), {mc: "A"})
    client.post(f"/questions/{mc}/delete")

    assert query("SELECT count(*) FROM answer") == [(1,)]
    assert query("SELECT automatic_score FROM question_score") == [(1,)]
    attempt = query("SELECT id FROM exam_attempt")[0][0]
    assert "Original choice" in client.get(f"/results/{attempt}").get_data(as_text=True)
    assert "1 of 1" in client.get("/results").get_data(as_text=True)


# SC-008 (FR-006)
def test_warning_when_the_question_was_answered(app, client, mc, add_mc, make_invite):
    untouched = add_mc("Nobody answered this", correct=1)
    take_exam(app, make_invite(token="done"), {mc: "A"}, submit=False)  # in progress counts too

    edit_page = client.get(f"/questions/{mc}/edit").get_data(as_text=True)
    delete_page = client.get(f"/questions/{mc}/delete").get_data(as_text=True)
    assert "already given" in edit_page and "already given" in delete_page
    assert "already given" not in client.get(f"/questions/{untouched}/edit").get_data(as_text=True)


# SC-009 (FR-007)
def test_only_examiners_can_edit_and_delete(app, mc, query):
    anonymous = app.test_client()
    assert anonymous.get(f"/questions/{mc}/edit").status_code == 302
    assert anonymous.post(f"/questions/{mc}/edit", data={"question_text": "x", "base_version": "1"}).status_code == 302
    assert anonymous.get(f"/questions/{mc}/delete").status_code == 302
    assert anonymous.post(f"/questions/{mc}/delete").status_code == 302
    assert query("SELECT deleted_at, current_version FROM question") == [(None, 1)]


# SC-010 (FR-008)
def test_an_exam_in_progress_is_not_affected(app, client, mc, add_mc, make_invite, query):
    other = add_mc("Second question", correct=1)
    token = make_invite(token="busy")
    candidate = take_exam(app, token, {}, submit=False)
    position = query("SELECT position FROM attempt_question WHERE question_id = ?", mc)[0][0]
    other_position = query("SELECT position FROM attempt_question WHERE question_id = ?", other)[0][0]

    edit_mc(client, mc, text="Edited mid-exam", options=("a", "b", "c"), correct="3")
    client.post(f"/questions/{other}/delete")

    assert "Original choice" in candidate.get(f"/exam/busy/q/{position}").get_data(as_text=True)
    assert "Edited mid-exam" not in candidate.get(f"/exam/busy/q/{position}").get_data(as_text=True)
    assert "Second question" in candidate.get(f"/exam/busy/q/{other_position}").get_data(as_text=True)
    answer = option_ids(app, mc, 1)["Original choice A"]
    assert candidate.post(f"/exam/busy/answers/{position}", data={"answer": answer}).status_code == 200
    candidate.post("/exam/busy/submit")
    assert query("SELECT automatic_score FROM question_score ORDER BY automatic_score DESC LIMIT 1") == [(1,)]


# EC-1
def test_concurrent_edits_the_second_is_rejected_with_input_kept(app, client, mc, examiner, make_examiner, query):
    second = make_examiner(name="Second Examiner", email="second@example.com")
    other_client = app.test_client()
    other_client.post("/login", data={"email": second["email"], "password": second["password"]})

    mine = edit_form(client, mc)
    theirs = edit_form(other_client, mc)
    assert edit_mc(client, mc, text="My edit", hidden=mine).status_code == 302

    response = edit_mc(other_client, mc, text="Their edit that must not win", hidden=theirs)
    page = response.get_data(as_text=True)
    assert response.status_code == 400 and "changed by someone else" in page
    assert "Their edit that must not win" in page  # their input is kept
    assert versions(query, mc) == [(1, "Original choice"), (2, "My edit")]


# EC-2
def test_saving_without_changes_makes_no_new_version(client, mc, query):
    response = edit_mc(client, mc, text="Original choice", options=("Original choice A", "Original choice B", "Original choice C"), correct="1")
    assert response.status_code == 302
    assert "No changes were made." in client.get(response.headers["Location"]).get_data(as_text=True)
    assert current_version(query, mc) == 1 and len(versions(query, mc)) == 1


def test_whitespace_only_differences_are_not_changes(client, mc, query):
    edit_mc(client, mc, text="  Original choice ", options=(" Original choice A", "Original choice B ", "Original choice C"), correct="1")
    assert current_version(query, mc) == 1


# EC-3
def test_deleting_twice_is_a_success(client, mc):
    client.post(f"/questions/{mc}/delete")
    response = client.post(f"/questions/{mc}/delete")
    assert response.status_code == 302
    assert "already deleted" in client.get(response.headers["Location"]).get_data(as_text=True)


def test_editing_or_confirming_a_deleted_question_is_not_found(client, mc):
    client.post(f"/questions/{mc}/delete")
    assert client.get(f"/questions/{mc}/edit").status_code == 404
    assert client.get(f"/questions/{mc}/delete").status_code == 404
    assert client.post("/questions/does-not-exist/delete").status_code == 404


# EC-4
def test_double_click_on_save_applies_the_edit_once(client, mc, query):
    hidden = edit_form(client, mc)
    edit_mc(client, mc, text="Once", hidden=hidden)
    edit_mc(client, mc, text="Once", hidden=hidden)
    assert current_version(query, mc) == 2 and len(versions(query, mc)) == 2


# EC-5: input kept after a failed save
def test_input_is_kept_after_a_rejected_edit_and_retry_works(client, mc, query):
    hidden = edit_form(client, mc)
    failed = edit_mc(client, mc, text="Keep this text", options=("a", "", "c"), hidden=hidden)
    page = failed.get_data(as_text=True)
    assert "Keep this text" in page and 'value="a"' in page

    retry_hidden = {
        "form_token": re.search(r'name="form_token" value="([^"]+)"', page).group(1),
        "base_version": re.search(r'name="base_version" value="([^"]+)"', page).group(1),
    }
    assert edit_mc(client, mc, text="Keep this text", options=("a", "b", "c"), hidden=retry_hidden).status_code == 302
    assert current_version(query, mc) == 2


def test_malformed_base_version_is_a_bad_request(client, mc):
    hidden = {**edit_form(client, mc), "base_version": "abc"}
    assert edit_mc(client, mc, hidden=hidden).status_code == 400


# NFR-003: all or nothing
def test_a_failing_edit_leaves_no_partial_version(app, client, mc, query, monkeypatch):
    from app import qbank

    real = qbank._insert_version

    def broken(db, question_id, version, kind, text, content, created_by):
        real(db, question_id, version, kind, text, content, created_by)
        raise RuntimeError("boom after writing the version")

    monkeypatch.setattr(qbank, "_insert_version", broken)
    with pytest.raises(RuntimeError):
        edit_mc(client, mc)
    assert current_version(query, mc) == 1 and len(versions(query, mc)) == 1
    assert query("SELECT count(*) FROM mc_option WHERE question_id = ?", mc) == [(3,)]
