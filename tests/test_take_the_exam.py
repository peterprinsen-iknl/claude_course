"""Acceptance tests for docs/specs/005-take-the-exam.md."""

import json
import re

import pytest

from conftest import option_ids

TOKEN = "candidate-token"


@pytest.fixture
def questions(add_mc, add_open):
    """Three questions: two multiple-choice and one open."""
    return {
        "mc1": add_mc("Which card means no lift", correct=2),
        "mc2": add_mc("How many attempts", correct=1),
        "open": add_open("List the attempts", "7391, 7392+"),
    }


@pytest.fixture
def invite(make_invite):
    return make_invite(token=TOKEN)


def start(client, token=TOKEN):
    return client.post(f"/exam/{token}/start")


@pytest.fixture
def started(client, questions, invite):
    start(client)
    return client


def attempt_rows(query):
    return query(
        """SELECT aq.position, aq.question_id FROM attempt_question aq ORDER BY aq.position"""
    )


def question_page_text(client, position):
    return client.get(f"/exam/{TOKEN}/q/{position}").get_data(as_text=True)


def position_of(query, question_id):
    return query("SELECT position FROM attempt_question WHERE question_id = ?", question_id)[0][0]


def save(client, position, **data):
    return client.post(f"/exam/{TOKEN}/answers/{position}", data=data)


def answers(query):
    return query("SELECT aq.position, a.selected_option_id, a.entries FROM answer a JOIN attempt_question aq ON aq.id = a.attempt_question_id ORDER BY aq.position")


# SC-001 (FR-001, FR-002)
def test_welcome_page_shows_name_and_instructions_without_starting(client, questions, invite, query):
    page = client.get(f"/exam/{TOKEN}").get_data(as_text=True)
    assert "Welcome, Jan de Vries" in page
    assert "no time limit" in page.lower()
    assert "one attempt" in page
    assert "<strong>3</strong> questions" in page
    assert query("SELECT status FROM invite") == [("invited",)]
    assert query("SELECT count(*) FROM exam_attempt") == [(0,)]


# SC-002 (FR-002)
def test_start_creates_the_attempt_and_shows_a_question(client, questions, invite, query):
    response = start(client)
    assert response.status_code == 302
    page = client.get(response.headers["Location"], follow_redirects=True).get_data(as_text=True)
    assert "Question 1 of 3" in page
    assert query("SELECT status FROM invite") == [("started",)]
    assert query("SELECT count(*) FROM attempt_question") == [(3,)]


# SC-003 (FR-003)
def test_every_candidate_gets_all_questions_in_their_own_order(app, add_mc, make_invite, query):
    ids = [add_mc(f"Question number {i}", correct=1) for i in range(12)]
    orders = []
    for n in range(3):
        token = make_invite(token=f"t{n}")
        start(app.test_client(), token)
        orders.append(
            [r[0] for r in query(
                """SELECT aq.question_id FROM attempt_question aq JOIN exam_attempt a ON a.id = aq.attempt_id
                   JOIN invite i ON i.id = a.invite_id WHERE i.token = ? ORDER BY aq.position""", token)]
        )
    assert all(sorted(order) == sorted(ids) for order in orders)
    assert len({tuple(o) for o in orders}) > 1  # 12! orderings: three identical orders would mean no shuffling


def test_option_order_is_shuffled_and_fixed(app, add_mc, make_invite, query):
    add_mc("Only question", correct=1)
    orders = set()
    for n in range(8):
        token = make_invite(token=f"s{n}")
        start(app.test_client(), token)
        orders.add(query("SELECT option_order FROM attempt_question aq JOIN exam_attempt a ON a.id = aq.attempt_id JOIN invite i ON i.id = a.invite_id WHERE i.token = ?", token)[0][0])
    assert len(orders) > 1  # 6 permutations: eight identical draws is (1/6)^7 unlikely

    client = app.test_client()
    first = client.get("/exam/s0/q/1").get_data(as_text=True)
    assert client.get("/exam/s0/q/1").get_data(as_text=True) == first


# SC-004 (FR-004)
def test_changing_a_multiple_choice_answer_keeps_only_the_last(app, started, questions, query):
    position = position_of(query, questions["mc1"])
    options = option_ids(app, questions["mc1"])
    assert save(started, position, answer=options["Which card means no lift A"]).status_code == 200
    assert save(started, position, answer=options["Which card means no lift C"]).status_code == 200
    assert answers(query) == [(position, options["Which card means no lift C"], None)]
    page = question_page_text(started, position)
    assert re.search(rf'value="{options["Which card means no lift C"]}"\s+checked', page)


def test_an_option_of_another_question_is_refused(app, started, questions, query):
    position = position_of(query, questions["mc1"])
    foreign = option_ids(app, questions["mc2"])["How many attempts A"]
    response = save(started, position, answer=foreign)
    assert response.status_code == 422
    assert answers(query) == []


# SC-005 (FR-005)
def test_open_answer_is_stored_as_entries(started, questions, query):
    position = position_of(query, questions["open"])
    assert save(started, position, series="60, 65, 70+").status_code == 200
    stored = answers(query)
    assert [(p, json.loads(e)) for p, _o, e in stored] == [(position, [[60, 0], [65, 0], [70, 1]])]
    assert "60, 65, 70+" in question_page_text(started, position)


# SC-006 (FR-005)
@pytest.mark.parametrize("text", ["60, abc", "60, 60", "6.5", "-3", "60,,70"])
def test_invalid_open_answer_is_flagged_and_not_saved(started, questions, query, text):
    position = position_of(query, questions["open"])
    response = save(started, position, series=text)
    assert response.status_code == 422 and response.get_json()["error"]
    assert answers(query) == []


def test_invalid_input_stays_on_screen_without_script(started, questions, query):
    position = position_of(query, questions["open"])
    response = started.post(f"/exam/{TOKEN}/q/{position}", data={"series": "60, abc", "goto": "review"})
    page = response.get_data(as_text=True)
    assert response.status_code == 422
    assert "60, abc" in page and "not valid" in page
    assert answers(query) == []


def test_blank_answer_clears_the_question(started, questions, query):
    position = position_of(query, questions["open"])
    save(started, position, series="60")
    assert len(answers(query)) == 1
    save(started, position, series="  ")
    assert answers(query) == []


# SC-007 (FR-006)
def test_there_is_no_time_limit(client, started, questions, query, fake_clock):
    fake_clock.advance(days=3)
    position = position_of(query, questions["open"])
    assert save(client, position, series="60").status_code == 200
    assert client.get(f"/exam/{TOKEN}", follow_redirects=True).status_code == 200


# SC-008 (FR-007)
def test_free_navigation_and_unanswered_markers(app, started, questions, query):
    first = position_of(query, questions["mc1"])
    options = option_ids(app, questions["mc1"])
    save(started, first, answer=options["Which card means no lift A"])

    # The navigation form carries the current selection, so moving on never loses it.
    started.post(f"/exam/{TOKEN}/q/{first}", data={"goto": "3", "answer": options["Which card means no lift A"]})
    page = question_page_text(started, 3)
    assert "Question 3 of 3" in page
    assert f'aria-label="Question {first}, answered"' in page
    assert re.search(r'aria-label="Question \d, not answered"', page)

    back = started.post(f"/exam/{TOKEN}/q/3", data={"goto": str(first)})
    assert back.headers["Location"].endswith(f"/q/{first}")
    assert "checked" in question_page_text(started, first) if first != 3 else True
    assert answers(query)  # still there


# SC-009 (FR-008)
def test_answers_are_stored_when_given(app, started, questions, query):
    position = position_of(query, questions["mc2"])
    save(started, position, answer=option_ids(app, questions["mc2"])["How many attempts B"])
    assert len(answers(query)) == 1  # saved without pressing a button, before any navigation


# SC-010 (FR-009): the browser side; the server keeps the saved state
def test_page_script_warns_retries_and_keeps_input(started, questions, query):
    page = question_page_text(started, 1)
    assert "Connection lost" in page and "setTimeout(save, 5000)" in page and "'online'" in page
    assert "X-CSRF-Token" in page


# SC-011 (FR-010)
def test_resume_on_another_device_with_same_order(app, started, questions, query):
    options = option_ids(app, questions["mc1"])
    position = position_of(query, questions["mc1"])
    save(started, position, answer=options["Which card means no lift B"])
    order_before = attempt_rows(query)

    phone = app.test_client()
    response = phone.get(f"/exam/{TOKEN}")
    assert response.status_code == 302 and "/q/" in response.headers["Location"]
    page = phone.get(f"/exam/{TOKEN}/q/{position}").get_data(as_text=True)
    assert re.search(rf'value="{options["Which card means no lift B"]}"\s+checked', page)
    assert attempt_rows(query) == order_before


def test_resume_goes_to_the_first_unanswered_question(app, started, questions, query):
    rows = query("SELECT position, question_id FROM attempt_question ORDER BY position")
    first_question = rows[0][1]
    if first_question == questions["open"]:
        save(started, 1, series="1")
    else:
        save(started, 1, answer=next(iter(option_ids(app, first_question).values())))
    response = app.test_client().get(f"/exam/{TOKEN}")
    assert response.headers["Location"].endswith("/q/2")


# SC-012 (FR-011)
def test_review_warns_about_unanswered_questions(started, questions, query):
    save(started, position_of(query, questions["open"]), series="1")
    page = started.get(f"/exam/{TOKEN}/submit").get_data(as_text=True)
    assert "not answered 2 of 3 questions" in page
    assert "cannot change your answers" in page


# SC-013 (FR-012, FR-013)
def test_submit_confirms_and_locks_the_exam(app, started, questions, query):
    position = position_of(query, questions["open"])
    save(started, position, series="7391")
    response = started.post(f"/exam/{TOKEN}/submit")
    assert response.status_code == 302

    page = started.get(response.headers["Location"]).get_data(as_text=True)
    assert "Exam submitted" in page and "result will follow later" in page
    assert not re.search(r"\d+ of \d+|\d+%|passed|failed", page.split("<body>")[1], re.I)
    assert query("SELECT status FROM invite") == [("submitted",)]
    assert query("SELECT submitted_at IS NOT NULL FROM exam_attempt") == [(1,)]

    assert save(started, position, series="1").status_code == 409  # answers can no longer change
    assert started.get(f"/exam/{TOKEN}/q/1").status_code == 302


# SC-014 (FR-014)
def test_progress_indicator(started, questions, query):
    save(started, position_of(query, questions["open"]), series="1")
    assert "1 of 3 answered" in question_page_text(started, 1)
    assert save(started, position_of(query, questions["open"]), series="1").get_json()["answered"] == 1


# SC-015 (FR-015) and spec 004 EC-4 / SC-010
def test_revoked_invite_cannot_answer_but_answers_are_kept(app, client, examiner_client, started, questions, query):
    position = position_of(query, questions["open"])
    save(started, position, series="60, 65")
    invite_id = query("SELECT id FROM invite")[0][0]
    examiner_client.post(f"/invites/{invite_id}/revoke")

    response = save(started, position, series="1")
    assert response.status_code == 403
    assert client.get(f"/exam/{TOKEN}").status_code == 403
    assert client.get(f"/exam/{TOKEN}/q/1").status_code == 403
    assert client.post(f"/exam/{TOKEN}/submit").status_code == 403
    assert query("SELECT status FROM invite") == [("revoked",)]
    assert len(answers(query)) == 1  # the answer given before revoking is kept


# NFR-004: correct answers never reach the candidate
def test_correct_answers_are_not_sent_to_the_browser(started, questions, query):
    position = position_of(query, questions["open"])
    page = question_page_text(started, position)
    assert "7391" not in page and "7392" not in page
    for p in (1, 2, 3):
        text = question_page_text(started, p)
        assert "is_correct" not in text and "correct_option" not in text


# NFR-003: one candidate cannot touch another's attempt
def test_links_are_isolated(app, started, questions, make_invite, query):
    other = make_invite(token="other-token", name="Other Person")
    other_client = app.test_client()
    assert other_client.get("/exam/other-token/q/1").status_code == 302  # not started: back to the welcome page
    assert other_client.post("/exam/other-token/answers/1", data={"series": "1"}).status_code == 409
    assert answers(query) == []


# EC-1: two devices at the same time
def test_last_write_wins_and_there_is_one_attempt(app, started, questions, query):
    position = position_of(query, questions["open"])
    laptop, phone = app.test_client(), app.test_client()
    save(laptop, position, series="1")
    save(phone, position, series="2")
    assert [json.loads(e) for _p, _o, e in answers(query)] == [[[2, 0]]]
    assert query("SELECT count(*) FROM exam_attempt") == [(1,)]


# EC-2
def test_double_click_on_start_and_submit(client, questions, invite, query):
    start(client)
    start(client)
    assert query("SELECT count(*) FROM exam_attempt") == [(1,)] and query("SELECT count(*) FROM attempt_question") == [(3,)]
    client.post(f"/exam/{TOKEN}/submit")
    assert client.post(f"/exam/{TOKEN}/submit").status_code == 302
    assert query("SELECT status FROM invite") == [("submitted",)]


# EC-6
def test_exam_does_not_start_without_questions(client, invite, query):
    response = start(client)
    page = client.get(response.headers["Location"]).get_data(as_text=True)
    assert "no questions" in page
    assert query("SELECT status FROM invite") == [("invited",)]
    assert query("SELECT count(*) FROM exam_attempt") == [(0,)]


# EC-8, EC-9
def test_refresh_and_back_restore_saved_state(started, questions, query):
    position = position_of(query, questions["open"])
    save(started, position, series="12, 13")
    assert "12, 13" in question_page_text(started, position)
    assert "12, 13" in question_page_text(started, position)


def test_unknown_question_position_goes_to_a_valid_one(started):
    assert started.get(f"/exam/{TOKEN}/q/99").status_code == 302


def test_cannot_save_before_starting(client, questions, invite):
    assert save(client, 1, series="1").status_code == 409


def test_unknown_token_endpoints(client):
    assert client.post("/exam/nope/start").status_code == 404
    assert client.post("/exam/nope/answers/1", data={"series": "1"}).status_code == 404
    assert client.get("/exam/nope/submit").status_code == 404
    assert client.post("/exam/nope/submit").status_code == 404
