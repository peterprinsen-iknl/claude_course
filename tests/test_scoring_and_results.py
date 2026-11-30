"""Acceptance tests for docs/specs/006-scoring-and-results.md."""

import csv
import io

import pytest

from app.scoring import summarize
from conftest import option_ids

@pytest.fixture
def bank(add_mc, add_open):
    """Five multiple-choice questions (1 point each) and one open question (4 points): 9 points in total."""
    questions = {}
    for n in range(1, 6):
        text = f"Choice question {n}"
        questions[f"mc{n}"] = (add_mc(text, correct=1), text)  # option A is always correct
    questions["open"] = (add_open("List the attempts", "7391, 7392+"), "List the attempts")
    return questions


def take_exam(app, bank, token, answers, name="Jan de Vries", submit=True):
    """A candidate takes the exam. answers: {"mc1": "A", "open": "7391, 7392+"}; missing = unanswered."""
    client = app.test_client()
    client.post(f"/exam/{token}/start")
    with app.app_context():
        from app.db import get_db

        positions = {
            row["question_id"]: row["position"]
            for row in get_db().execute(
                """SELECT aq.question_id, aq.position FROM attempt_question aq
                   JOIN exam_attempt a ON a.id = aq.attempt_id JOIN invite i ON i.id = a.invite_id WHERE i.token = ?""",
                (token,),
            )
        }
    for key, value in answers.items():
        question_id, text = bank[key]
        data = {"series": value} if key == "open" else {"answer": option_ids(app, question_id)[f"{text} {value}"]}
        response = client.post(f"/exam/{token}/answers/{positions[question_id]}", data=data)
        assert response.status_code == 200, response.get_data(as_text=True)
    if submit:
        assert client.post(f"/exam/{token}/submit").status_code == 302
    return client


@pytest.fixture
def exam(app, bank, make_invite):
    """take(token_suffix, answers) -> candidate client; creates the invite too."""

    def take(answers, name="Jan de Vries", email=None, submit=True):
        token = make_invite(name=name, email=email)
        return token, take_exam(app, bank, token, answers, name, submit)

    return take


def scores(query):
    return query(
        """SELECT aq.position, s.max_score, s.automatic_score, s.override_score
             FROM question_score s JOIN attempt_question aq ON aq.id = s.attempt_question_id ORDER BY aq.position"""
    )


def score_by_question(query, bank, key):
    return query(
        """SELECT s.automatic_score FROM question_score s JOIN attempt_question aq ON aq.id = s.attempt_question_id
            WHERE aq.question_id = ?""",
        bank[key][0],
    )[0][0]


def attempt_id(query, email=None):
    if email:
        return query(
            "SELECT a.id FROM exam_attempt a JOIN invite i ON i.id = a.invite_id WHERE i.candidate_email = ?", email
        )[0][0]
    return query("SELECT id FROM exam_attempt")[0][0]


def item_id(query, bank, key, aid=None):
    return query(
        "SELECT id FROM attempt_question WHERE question_id = ? AND attempt_id = ?", bank[key][0], aid or attempt_id(query)
    )[0][0]


def revision(query, item):
    return query("SELECT revision FROM question_score WHERE attempt_question_id = ?", item)[0][0]


def override(client, aid, item, score, note="Reason", rev=0, **extra):
    return client.post(
        f"/results/{aid}/questions/{item}/override", data={"score": score, "note": note, "revision": rev, **extra}
    )


ALL_RIGHT = {"mc1": "A", "mc2": "A", "mc3": "A", "mc4": "A", "mc5": "A", "open": "7391, 7392+"}


# SC-001, SC-002 (FR-001)
def test_multiple_choice_is_scored_one_or_zero(app, exam, bank, query):
    exam({"mc1": "A", "mc2": "A", "mc3": "B"})  # mc4, mc5 blank
    assert [score_by_question(query, bank, k) for k in ("mc1", "mc2", "mc3", "mc4", "mc5")] == [1, 1, 0, 0, 0]


# SC-003, SC-004 (FR-002)
@pytest.mark.parametrize(
    "answer, expected",
    [
        ("7391, 7392+", 4),
        ("7392+, 7391", 4),  # order does not matter
        ("7391", 3),  # one missing
        ("7391, 7392+, 7393", 3),  # one extra
        ("7391, 7392", 2),  # 7392 instead of 7392+: one wrong = missing + extra
        ("1, 2, 3, 4, 5, 6", 0),  # never below 0
        ("", 2),  # unanswered: both correct entries are missing, 4 - 2
    ],
)
def test_open_question_scoring(app, exam, bank, query, answer, expected):
    exam({"open": answer} if answer else {})
    assert score_by_question(query, bank, "open") == expected


# SC-006 (FR-004)
def test_total_percentage_and_pass_rule():
    assert summarize(41, 50)["percentage_text"] == "82%"
    assert summarize(40, 50)["passed"] is True  # exactly 80%
    assert summarize(39, 50)["passed"] is False  # 78%
    assert summarize(7, 9)["percentage_text"] == "77.8%"
    assert summarize(0, 0)["passed"] is None


# SC-007 (FR-005)
def test_review_shows_answer_correct_answer_and_automatic_score(app, examiner_client, exam, bank, query):
    exam({"mc1": "B", "open": "7391"})
    page = examiner_client.get(f"/results/{attempt_id(query)}").get_data(as_text=True)
    assert "Choice question 1 B" in page  # the candidate's answer
    assert "Choice question 1 A" in page  # the correct answer
    assert "7391" in page and "7391, 7392+" in page
    assert "3 of 4" in page  # automatic score of the open question
    assert "(no answer)" in page
    assert "Jan de Vries" in page


# SC-008 (FR-006)
def test_override_with_note_recalculates_and_keeps_the_automatic_score(app, examiner_client, exam, bank, query):
    exam({"mc1": "B"})  # 0 of 1
    aid, item = attempt_id(query), item_id(query, bank, "mc1")
    response = override(examiner_client, aid, item, 1, note="Ambiguous wording", rev=revision(query, item))
    assert response.status_code == 302

    assert query("SELECT automatic_score, override_score, override_note FROM question_score WHERE attempt_question_id = ?", item) == [(0, 1, "Ambiguous wording")]
    page = examiner_client.get(f"/results/{aid}").get_data(as_text=True)
    assert "3 of 9" in page and "Ambiguous wording" in page  # 1 (overridden) + 2 for the unanswered open question and "overridden by Anna Examiner" in page
    assert query("SELECT overridden_by IS NOT NULL, overridden_at IS NOT NULL FROM question_score WHERE attempt_question_id = ?", item) == [(1, 1)]


# SC-009 (FR-006)
@pytest.mark.parametrize(
    "score, note, fragment",
    [
        ("1", "", "Add a note"),
        ("1", "   ", "Add a note"),
        ("5", "note", "between 0 and 1"),
        ("-1", "note", "between 0 and 1"),
        ("abc", "note", "whole number"),
        ("", "note", "whole number"),
        ("1", "x" * 1001, "at most 1000"),
    ],
)
def test_invalid_overrides_are_rejected(app, examiner_client, exam, bank, query, score, note, fragment):
    exam({"mc1": "B"})
    aid, item = attempt_id(query), item_id(query, bank, "mc1")
    response = override(examiner_client, aid, item, score, note, rev=revision(query, item))
    assert response.status_code == 400
    assert fragment in response.get_data(as_text=True)
    assert query("SELECT override_score FROM question_score WHERE attempt_question_id = ?", item) == [(None,)]


# SC-010 (FR-007)
def test_the_pass_mark_cannot_be_set(app, examiner_client, admin_client, exam, query):
    exam(ALL_RIGHT)
    page = examiner_client.get(f"/results/{attempt_id(query)}").get_data(as_text=True)
    assert "pass mark 80%" in page
    assert "pass_mark" not in page and "threshold" not in page.lower()
    assert admin_client.get("/settings").status_code == 404
    assert admin_client.post("/results/pass-mark", data={"value": "50"}).status_code in (404, 405)


# SC-011, SC-012 (FR-008)
def test_pass_and_fail_follow_the_scores_after_overrides(app, examiner_client, exam, bank, query):
    # 9 points in total: 8 passes (88.9%), 7 fails (77.8%).
    exam({"mc1": "A", "mc2": "A", "mc3": "A", "mc4": "A", "mc5": "A", "open": "7391, 7392"})  # 5 + 2 = 7
    aid = attempt_id(query)
    page = examiner_client.get(f"/results/{aid}").get_data(as_text=True)
    assert "Failed" in page and "7 of 9" in page

    item = item_id(query, bank, "open")
    override(examiner_client, aid, item, 3, rev=revision(query, item))  # 5 + 3 = 8
    assert "Passed" in examiner_client.get(f"/results/{aid}").get_data(as_text=True)


# SC-013 (FR-009), EC-11
def test_overview_lists_everyone_and_scores_only_submitted_attempts(app, examiner_client, exam, make_invite, query):
    exam(ALL_RIGHT, name="Done Candidate", email="done@example.com")
    exam({"mc1": "A"}, name="Busy Candidate", email="busy@example.com", submit=False)
    make_invite(name="Waiting Candidate", email="waiting@example.com")
    query("UPDATE invite SET status = 'revoked' WHERE candidate_email = 'waiting@example.com'")

    page = examiner_client.get("/results").get_data(as_text=True)
    for text in ("Done Candidate", "done@example.com", "9 of 9", "100%", "Passed", "Busy Candidate", "Waiting Candidate", "revoked", "started"):
        assert text in page
    rows = [r for r in csv.reader(io.StringIO(examiner_client.get("/results.csv").get_data(as_text=True)))]
    by_name = {r[0]: r for r in rows[1:]}
    assert by_name["Busy Candidate"][3:] == ["", "", "", ""]  # no score before submitting
    assert by_name["Waiting Candidate"][3:] == ["", "", "", ""]
    assert by_name["Done Candidate"][3:] == ["9 of 9", "100%", "Passed", "No"]


# SC-014 (FR-010)
def test_filter_and_sort(app, examiner_client, exam, query):
    exam(ALL_RIGHT, name="Alice Pass", email="alice@example.com")
    exam({"mc1": "A"}, name="Bob Fail", email="bob@example.com")
    exam({"mc1": "A", "mc2": "A"}, name="Carol Fail", email="carol@example.com")
    exam({}, name="Dan Pending", email="dan@example.com", submit=False)

    page = examiner_client.get("/results?outcome=failed&sort=percentage&dir=asc").get_data(as_text=True)
    assert "Alice Pass" not in page and "Dan Pending" not in page
    assert page.index("Bob Fail") < page.index("Carol Fail")

    page = examiner_client.get("/results?outcome=failed&sort=percentage&dir=desc").get_data(as_text=True)
    assert page.index("Carol Fail") < page.index("Bob Fail")

    assert "Dan Pending" in examiner_client.get("/results?status=started").get_data(as_text=True)
    assert "Alice Pass" not in examiner_client.get("/results?status=started").get_data(as_text=True)
    assert "Alice Pass" in examiner_client.get("/results?released=no&outcome=passed").get_data(as_text=True)
    assert "Alice Pass" not in examiner_client.get("/results?released=yes").get_data(as_text=True)


def test_rows_without_a_score_sort_last_in_both_directions(app, examiner_client, exam):
    exam(ALL_RIGHT, name="Alice Pass", email="alice@example.com")
    exam({}, name="Aaron Pending", email="aaron@example.com", submit=False)
    for direction in ("asc", "desc"):
        page = examiner_client.get(f"/results?sort=percentage&dir={direction}").get_data(as_text=True)
        assert page.index("Alice Pass") < page.index("Aaron Pending")


# SC-015 (FR-011), EC-6, EC-8
def test_csv_export_follows_the_filter(app, examiner_client, exam):
    exam(ALL_RIGHT, name="Alice Pass", email="alice@example.com")
    exam({"mc1": "A"}, name="Bob Fail", email="bob@example.com")
    response = examiner_client.get("/results.csv?outcome=passed")
    assert response.mimetype == "text/csv" and "attachment" in response.headers["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(response.get_data(as_text=True))))
    assert rows[0] == ["Name", "Email", "Status", "Total", "Percentage", "Result", "Released"]
    assert [r[0] for r in rows[1:]] == ["Alice Pass"]


def test_csv_neutralizes_formulas_and_quotes_special_characters(app, examiner_client, exam):
    exam({}, name='=HYPERLINK("http://evil")', email="a@example.com")
    exam({}, name='Smith, "Bob"\nJr', email="b@example.com")
    exam({}, name="@SUM(A1)", email="c@example.com")
    exam({}, name="+1", email="d@example.com")
    rows = list(csv.reader(io.StringIO(examiner_client.get("/results.csv").get_data(as_text=True))))
    names = {r[1]: r[0] for r in rows[1:]}
    assert names["a@example.com"].startswith("'=")
    assert names["b@example.com"] == 'Smith, "Bob"\nJr'
    assert names["c@example.com"].startswith("'@") and names["d@example.com"].startswith("'+")


# EC-10
def test_empty_overview_and_export(examiner_client):
    assert "No candidates to show" in examiner_client.get("/results").get_data(as_text=True)
    rows = list(csv.reader(io.StringIO(examiner_client.get("/results.csv").get_data(as_text=True))))
    assert len(rows) == 1


# SC-016 (FR-012)
def test_candidate_sees_nothing_until_release(app, examiner_client, exam, query):
    token, candidate = exam(ALL_RIGHT)
    page = candidate.get(f"/exam/{token}").get_data(as_text=True)
    assert "result will follow later" in page
    assert "9 of 9" not in page and "Passed" not in page

    aid = attempt_id(query)
    assert examiner_client.post(f"/results/{aid}/release").status_code == 302
    assert "Yes" in examiner_client.get("/results").get_data(as_text=True)


# SC-017 (FR-013)
def test_candidate_sees_the_released_result_without_detail(app, examiner_client, exam, bank, query):
    token, candidate = exam({"mc1": "A", "mc2": "A", "mc3": "A", "mc4": "A", "mc5": "A", "open": "7391, 7392+"})
    examiner_client.post(f"/results/{attempt_id(query)}/release")
    body = candidate.get(f"/exam/{token}").get_data(as_text=True).split("<body>")[1]
    assert "9 of 9" in body and "100%" in body and "Passed" in body
    assert "Choice question" not in body and "7391" not in body and "List the attempts" not in body


def test_failed_result_is_shown_as_failed(app, examiner_client, exam, query):
    token, candidate = exam({"mc1": "A", "mc2": "A"})
    examiner_client.post(f"/results/{attempt_id(query)}/release")
    body = candidate.get(f"/exam/{token}").get_data(as_text=True).split("<body>")[1]
    assert "4 of 9" in body and "44.4%" in body and "Failed" in body  # 2 correct + 2 for the unanswered open question


# SC-018 (FR-014)
def test_withdrawing_a_release_hides_the_result_again(app, examiner_client, exam, query):
    token, candidate = exam(ALL_RIGHT)
    aid = attempt_id(query)
    examiner_client.post(f"/results/{aid}/release")
    examiner_client.post(f"/results/{aid}/unrelease")
    assert "result will follow later" in candidate.get(f"/exam/{token}").get_data(as_text=True)
    assert "not released" in examiner_client.get(f"/results/{aid}").get_data(as_text=True)


# SC-019 (FR-015)
def test_only_examiners_can_review_override_release_and_export(app, examiner_client, exam, bank, query):
    exam(ALL_RIGHT)
    aid, item = attempt_id(query), item_id(query, bank, "mc1")
    anonymous = app.test_client()
    for path in ("/results", "/results.csv", f"/results/{aid}"):
        assert anonymous.get(path).status_code == 302
    for path in (f"/results/{aid}/release", f"/results/{aid}/unrelease", f"/results/{aid}/questions/{item}/override"):
        assert anonymous.post(path, data={"score": "1", "note": "x", "revision": "0"}).status_code == 302
    assert query("SELECT released_at FROM attempt_result") == [(None,)]
    assert query("SELECT override_score FROM question_score WHERE attempt_question_id = ?", item) == [(None,)]


# EC-1
def test_overriding_a_released_result_needs_confirmation_and_updates_it(app, examiner_client, exam, bank, query):
    token, candidate = exam({"mc1": "B"})
    aid, item = attempt_id(query), item_id(query, bank, "mc1")
    examiner_client.post(f"/results/{aid}/release")

    refused = override(examiner_client, aid, item, 1, rev=revision(query, item))
    assert refused.status_code == 400 and "already released" in refused.get_data(as_text=True)

    ok = override(examiner_client, aid, item, 1, rev=revision(query, item), confirm_released="1")
    assert ok.status_code == 302
    assert "3 of 9" in candidate.get(f"/exam/{token}").get_data(as_text=True)


# EC-3
def test_removing_an_override_restores_the_automatic_score(app, examiner_client, exam, bank, query):
    exam({"mc1": "B"})
    aid, item = attempt_id(query), item_id(query, bank, "mc1")
    override(examiner_client, aid, item, 1, rev=0)
    assert examiner_client.post(f"/results/{aid}/questions/{item}/override/remove").status_code == 302
    assert query("SELECT automatic_score, override_score, override_note FROM question_score WHERE attempt_question_id = ?", item) == [(0, None, None)]
    assert "2 of 9" in examiner_client.get(f"/results/{aid}").get_data(as_text=True)
    assert "There was no override" in examiner_client.get(
        examiner_client.post(f"/results/{aid}/questions/{item}/override/remove").headers["Location"]
    ).get_data(as_text=True)


# EC-4
def test_a_stale_override_is_rejected(app, examiner_client, exam, bank, query):
    exam({"mc1": "B"})
    aid, item = attempt_id(query), item_id(query, bank, "mc1")
    assert override(examiner_client, aid, item, 1, note="first", rev=0).status_code == 302
    stale = override(examiner_client, aid, item, 0, note="second", rev=0)  # still holds revision 0
    assert stale.status_code == 400 and "changed by someone else" in stale.get_data(as_text=True)
    assert query("SELECT override_score, override_note FROM question_score WHERE attempt_question_id = ?", item) == [(1, "first")]


# EC-5
def test_double_release_releases_once(app, examiner_client, exam, query):
    exam(ALL_RIGHT)
    aid = attempt_id(query)
    examiner_client.post(f"/results/{aid}/release")
    first = query("SELECT released_at FROM attempt_result")
    examiner_client.post(f"/results/{aid}/release")
    assert query("SELECT released_at FROM attempt_result") == first


# EC-7
def test_candidate_states_before_and_after_submit(app, exam, make_invite):
    token, candidate = exam({"mc1": "A"}, submit=False)
    assert candidate.get(f"/exam/{token}").status_code == 302  # still answering: back to the questions
    candidate.post(f"/exam/{token}/submit")
    assert "result follows later" in candidate.get(f"/exam/{token}").get_data(as_text=True) or "result will follow later" in candidate.get(f"/exam/{token}").get_data(as_text=True)


# EC-9
def test_a_deleted_question_is_still_scored_and_reviewable(app, examiner_client, exam, bank, query):
    candidate_token, candidate = exam({"mc1": "A"}, submit=False)
    query("UPDATE question SET deleted_at = '2026-01-01T00:00:00Z' WHERE id = ?", bank["mc1"][0])
    candidate.post(f"/exam/{candidate_token}/submit")
    assert score_by_question(query, bank, "mc1") == 1
    assert "Choice question 1" in examiner_client.get(f"/results/{attempt_id(query)}").get_data(as_text=True)


def test_only_submitted_attempts_are_reviewable(app, examiner_client, exam, query):
    exam({"mc1": "A"}, submit=False)
    assert examiner_client.get(f"/results/{attempt_id(query)}").status_code == 404
    assert examiner_client.get("/results/does-not-exist").status_code == 404


# Domain rules enforced by the database too
def test_database_keeps_scores_in_range(app, exam, bank, query):
    import sqlite3

    exam({"mc1": "A"})
    with pytest.raises(sqlite3.IntegrityError):
        query("UPDATE question_score SET override_score = 99, override_note = 'x'")
    with pytest.raises(sqlite3.IntegrityError):
        query("UPDATE question_score SET override_score = 1")  # an override needs a note


def test_scoring_happens_exactly_when_the_exam_is_submitted(app, exam, query):
    exam({"mc1": "A"}, submit=False)
    assert query("SELECT count(*) FROM question_score") == [(0,)]
    token = query("SELECT token FROM invite")[0][0]
    client = app.test_client()
    client.post(f"/exam/{token}/submit")
    client.post(f"/exam/{token}/submit")  # double click
    assert query("SELECT count(*) FROM question_score") == [(6,)]
    assert query("SELECT count(*) FROM attempt_result") == [(1,)]


# --- spec 009: questions answered correctly are highlighted on the review page -----------


def sections(page):
    """{question position: section class} for every question block on the review page."""
    import re

    return {
        int(position): classes
        for classes, position in re.findall(r'<section class="([^"]*)" data-position="(\d+)"', page)
    }


def position_in_review(query, bank, key, aid):
    return query(
        "SELECT position FROM attempt_question WHERE question_id = ? AND attempt_id = ?", bank[key][0], aid
    )[0][0]


def test_fully_correct_questions_are_light_green_with_a_label(app, examiner_client, exam, bank, query):
    exam({"mc1": "A", "mc2": "B", "open": "7391, 7392+"})  # mc1 and the open question are right, mc2 is wrong
    aid = attempt_id(query)
    page = examiner_client.get(f"/results/{aid}").get_data(as_text=True)
    found = sections(page)
    assert "full-marks" in found[position_in_review(query, bank, "mc1", aid)]
    assert "full-marks" in found[position_in_review(query, bank, "open", aid)]
    assert "full-marks" not in found[position_in_review(query, bank, "mc2", aid)]
    assert page.count("Full marks</p>") == 2  # the label does not rely on colour alone
    assert "#e0f4e0" in page  # the light green


# --- spec 010: everything below full marks is light red ----------------------------------

GREEN, RED = "question-result full-marks", "question-result incorrect"


def test_wrong_and_blank_questions_are_red_with_a_label(app, examiner_client, exam, bank, query):
    exam({"mc1": "B", "mc2": "A"})  # mc1 wrong, mc2 right, the other four questions blank
    aid = attempt_id(query)
    page = examiner_client.get(f"/results/{aid}").get_data(as_text=True)
    found = sections(page)
    assert found[position_in_review(query, bank, "mc1", aid)] == RED  # wrong
    assert found[position_in_review(query, bank, "mc3", aid)] == RED  # blank
    assert found[position_in_review(query, bank, "mc2", aid)] == GREEN
    assert page.count("Not fully correct</p>") == list(found.values()).count(RED)  # the label does not rely on colour alone
    assert "#fde4e4" in page  # the light red


def test_partly_correct_open_questions_are_red(app, examiner_client, exam, bank, query):
    exam({"open": "7391"})  # one entry missing: 3 of 4 points
    aid = attempt_id(query)
    assert any(row[1] == 4 and row[2] == 3 for row in scores(query))
    found = sections(examiner_client.get(f"/results/{aid}").get_data(as_text=True))
    assert found[position_in_review(query, bank, "open", aid)] == RED


def test_an_unanswered_open_question_that_still_scores_points_is_red(app, examiner_client, exam, bank, query):
    exam({})  # nothing answered: the open question scores 2 of 4 (spec 006 EC-12)
    aid = attempt_id(query)
    assert any(row[1] == 4 and row[2] == 2 for row in scores(query))
    found = sections(examiner_client.get(f"/results/{aid}").get_data(as_text=True))
    assert found[position_in_review(query, bank, "open", aid)] == RED


def test_every_question_is_either_green_or_red(app, examiner_client, exam, bank, query):
    exam({"mc1": "A", "mc2": "B", "open": "7391"})  # right, wrong, partial, and three blanks
    found = sections(examiner_client.get(f"/results/{attempt_id(query)}").get_data(as_text=True))
    assert len(found) == 6
    assert set(found.values()) <= {GREEN, RED}
    assert list(found.values()).count(GREEN) == 1


def test_the_highlight_follows_overrides(app, examiner_client, exam, bank, query):
    exam({"mc1": "A", "mc2": "B"})  # mc1 right, mc2 wrong
    aid = attempt_id(query)
    right, wrong = item_id(query, bank, "mc1"), item_id(query, bank, "mc2")
    p_right, p_wrong = position_in_review(query, bank, "mc1", aid), position_in_review(query, bank, "mc2", aid)
    page = lambda: sections(examiner_client.get(f"/results/{aid}").get_data(as_text=True))  # noqa: E731
    assert page()[p_right] == GREEN and page()[p_wrong] == RED

    override(examiner_client, aid, wrong, 1, rev=revision(query, wrong))  # up to full marks
    override(examiner_client, aid, right, 0, rev=revision(query, right))  # down to zero
    assert page()[p_wrong] == GREEN and page()[p_right] == RED

    examiner_client.post(f"/results/{aid}/questions/{wrong}/override/remove")  # back to the automatic score
    assert page()[p_wrong] == RED


def test_true_false_questions_are_highlighted_too(app, examiner_client, add_tf_for_review, make_invite, query):
    qid = add_tf_for_review("Highlighted statement", True)
    token = make_invite(token="tf-highlight")
    candidate = app.test_client()
    candidate.post(f"/exam/{token}/start")
    from app.db import get_db

    with app.app_context():
        position = get_db().execute("SELECT position FROM attempt_question WHERE question_id = ?", (qid,)).fetchone()[0]
    candidate.post(f"/exam/{token}/answers/{position}", data={"answer": option_ids(app, qid)["True"]})
    candidate.post(f"/exam/{token}/submit")
    aid = attempt_id(query)
    found = sections(examiner_client.get(f"/results/{aid}").get_data(as_text=True))
    assert "full-marks" in found[position]


def test_a_wrong_true_false_answer_is_red(app, examiner_client, add_tf_for_review, make_invite, query):
    qid = add_tf_for_review("Wrong statement", True)
    token = make_invite(token="tf-red")
    candidate = app.test_client()
    candidate.post(f"/exam/{token}/start")
    from app.db import get_db

    with app.app_context():
        position = get_db().execute("SELECT position FROM attempt_question WHERE question_id = ?", (qid,)).fetchone()[0]
    candidate.post(f"/exam/{token}/answers/{position}", data={"answer": option_ids(app, qid)["False"]})  # wrong
    candidate.post(f"/exam/{token}/submit")
    found = sections(examiner_client.get(f"/results/{attempt_id(query)}").get_data(as_text=True))
    assert found[position] == RED


def test_candidates_never_see_the_highlight(app, examiner_client, exam, query):
    token, candidate = exam(ALL_RIGHT)
    examiner_client.post(f"/results/{attempt_id(query)}/release")
    body = candidate.get(f"/exam/{token}").get_data(as_text=True)
    assert "full-marks" not in body and "#e0f4e0" not in body
    assert "question-result" not in body and "#fde4e4" not in body and "Not fully correct" not in body


@pytest.fixture
def add_tf_for_review(app, examiner):
    from app import qbank

    def make(text, correct):
        with app.app_context():
            return qbank.create_question(qbank.TRUE_FALSE, text, correct, examiner["id"])

    return make
