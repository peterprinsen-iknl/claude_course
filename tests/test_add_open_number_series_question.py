"""Acceptance tests for docs/specs/002-add-open-number-series-question.md."""

import re
import sqlite3

import pytest

from app import create_app
from app.migrations import MIGRATIONS
from app.series import count_errors, format_series, parse_series, score_open_answer

URL = "/questions/open/new"


@pytest.fixture
def client(examiner_client):
    return examiner_client


def token_of(response):
    return re.search(r'name="form_token" value="([^"]+)"', response.get_data(as_text=True)).group(1)


def submit(client, text="List the attempts.", series="60, 65, 70, 70+", token=None):
    token = token or token_of(client.get(URL))
    return client.post(URL, data={"form_token": token, "question_text": text, "series": series})


@pytest.fixture
def question_count(query):
    return lambda: query("SELECT count(*) FROM question WHERE type = 'open-number-series'")[0][0]


# SC-001 (FR-001, FR-002, FR-006, FR-008)
def test_valid_open_question_is_stored_with_confirmation(client, query):
    response = submit(client)
    assert response.status_code == 302
    assert query("SELECT type, current_version FROM question") == [("open-number-series", 1)]
    assert query("SELECT number, has_plus, position FROM series_entry ORDER BY position") == [
        (60, 0, 1),
        (65, 0, 2),
        (70, 0, 3),
        (70, 1, 4),
    ]
    page = client.get(response.headers["Location"]).get_data(as_text=True)
    assert "Question saved." in page
    assert 'name="series"' in page  # ready to add another


# FR-002: the maximum score is fixed
def test_form_has_no_score_field_and_states_four_points(client):
    page = client.get(URL).get_data(as_text=True)
    assert "max_score" not in page and "maximum score" not in page.lower()
    assert "worth 4 points" in page


# SC-002..SC-004 (FR-003)
def test_scoring_rule_examples():
    correct = [(60, False), (65, False), (70, False)]
    assert count_errors(correct, [(60, False), (70, False), (75, False)]) == 2
    assert score_open_answer(correct, [(60, False), (70, False), (75, False)]) == 2  # SC-002
    assert score_open_answer([(60, False), (65, False)], [(1, False), (2, False), (3, False), (4, False)]) == 0  # SC-003
    assert score_open_answer(correct, [(70, False), (60, False), (65, False)]) == 4  # SC-004: order is ignored


def test_plus_makes_a_different_entry():
    assert score_open_answer([(70, False)], [(70, True)]) == 2  # one wrong = missing + extra
    assert score_open_answer([(70, True)], [(70, True)]) == 4


def test_unanswered_open_question_scores_four_minus_the_missing_entries():
    assert score_open_answer([(60, False)], []) == 3
    assert score_open_answer([(60, False), (65, False), (70, False)], []) == 1
    assert score_open_answer([(1, False), (2, False), (3, False), (4, False), (5, False)], []) == 0  # never below 0


# SC-005 (FR-004)
@pytest.mark.parametrize(
    "series, fragment",
    [
        ("60, abc, 70", 'Entry 2 ("abc") is not valid'),
        ("60, -5", "is not valid"),
        ("60, 2.5", "is not valid"),
        ("60, 70++", "is not valid"),
        ("60, +70", "is not valid"),
        ("60, 7 0", "is not valid"),
        ("60,,70", "Entry 2 is empty"),
        ("60, 70,", "Entry 3 is empty"),
        ("", "Enter at least one number."),
        ("   ", "Enter at least one number."),
    ],
)
def test_invalid_series_is_rejected(client, question_count, series, fragment):
    response = submit(client, series=series)
    assert response.status_code == 400
    assert fragment in response.get_data(as_text=True).replace("&#34;", '"')
    assert question_count() == 0


# SC-006 (FR-004)
def test_empty_text_is_rejected(client, question_count):
    response = submit(client, text=" ")
    assert response.status_code == 400
    assert "Enter the question text." in response.get_data(as_text=True)
    assert question_count() == 0


# SC-007 (FR-005)
def test_duplicate_entries_are_rejected(client, question_count):
    response = submit(client, series="60, 65, 65")
    assert response.status_code == 400
    assert "Entries must be different" in response.get_data(as_text=True)
    assert question_count() == 0


def test_leading_zeros_do_not_hide_duplicates(client, question_count):
    assert submit(client, series="65, 065").status_code == 400
    assert question_count() == 0


# SC-008 (FR-005)
def test_70_and_70_plus_are_distinct(client, query):
    assert submit(client, series="60, 70, 70+").status_code == 302
    assert query("SELECT count(*) FROM series_entry") == [(3,)]


# SC-009 (FR-007)
def test_only_examiners_can_add_open_questions(app, question_count):
    anonymous = app.test_client()
    assert anonymous.get(URL).status_code == 302
    assert anonymous.post(URL, data={"question_text": "x", "series": "1"}).status_code == 302
    assert question_count() == 0


# EC-1, EC-2
def test_text_over_limit_is_rejected(client, question_count):
    assert submit(client, text="x" * 501).status_code == 400
    assert question_count() == 0


def test_eleven_entries_are_rejected_and_ten_accepted(client, question_count):
    assert submit(client, series=", ".join(str(n) for n in range(11))).status_code == 400
    assert "at most 10 entries" in submit(client, series=", ".join(str(n) for n in range(11))).get_data(as_text=True)
    assert submit(client, series=", ".join(str(n) for n in range(10))).status_code == 302


# EC-3
def test_double_submit_creates_one_question(client, question_count):
    token = token_of(client.get(URL))
    submit(client, token=token)
    submit(client, token=token)
    assert question_count() == 1


# EC-5
def test_whitespace_around_entries_is_ignored(client, query):
    assert submit(client, series=" 60 ,  65+  ").status_code == 302
    assert query("SELECT number, has_plus FROM series_entry ORDER BY position") == [(60, 0), (65, 1)]


# EC-7: input is kept after an error
def test_input_is_kept_after_an_error(client):
    page = submit(client, text="Keep me", series="60, abc").get_data(as_text=True)
    assert "Keep me" in page and "60, abc" in page


def test_user_text_is_escaped(client):
    page = submit(client, text="<b>x</b>", series="abc").get_data(as_text=True)
    assert "<b>x</b>" not in page and "&lt;b&gt;x&lt;/b&gt;" in page


# Domain rules enforced by the database too
def test_database_rejects_duplicate_series_entries(app, client):
    submit(client, series="60")
    with app.app_context():
        from app.db import get_db

        db = get_db()
        qid = db.execute("SELECT id FROM question").fetchone()["id"]
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO series_entry (id, question_id, version, number, has_plus, position) VALUES ('d', ?, 1, 60, 0, 2)",
                (qid,),
            )


def test_series_helpers_round_trip():
    entries, error = parse_series("60, 65, 70, 70+")
    assert error is None
    assert format_series(entries) == "60, 65, 70, 70+"


# Question bank list shows both types
def test_question_list_shows_both_types(client):
    submit(client, text="An open one")
    client.post(
        "/questions/multiple-choice/new",
        data={
            "form_token": token_of(client.get("/questions/multiple-choice/new")),
            "question_text": "A choice one",
            "option_1": "a",
            "option_2": "b",
            "option_3": "c",
            "correct": "1",
        },
    )
    page = client.get("/questions").get_data(as_text=True)
    assert "An open one" in page and "A choice one" in page
    assert "open" in page and "multiple-choice" in page


# Migration 3 keeps data created with the earlier schema
def test_migration_keeps_questions_made_with_the_first_schema(tmp_path):
    path = str(tmp_path / "old.sqlite")
    conn = sqlite3.connect(path)
    conn.executescript(MIGRATIONS[0])
    conn.executescript(MIGRATIONS[1])
    conn.execute("INSERT INTO question (id, type, text, created_by) VALUES ('q1', 'multiple-choice', 'Old question', 'placeholder-user')")
    for position, text in enumerate(["a", "b", "c"], start=1):
        conn.execute(
            "INSERT INTO answer_option (id, question_id, text, is_correct, position) VALUES (?, 'q1', ?, ?, ?)",
            (f"o{position}", text, int(position == 2), position),
        )
    conn.execute("PRAGMA user_version = 2")
    conn.commit()
    conn.close()

    app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE": path})
    from app import qbank

    with app.app_context():
        question = qbank.load_current("q1")
    assert question["text"] == "Old question"
    assert [o["text"] for o in question["options"]] == ["a", "b", "c"]
    assert question["correct_option_id"] == "o2"
