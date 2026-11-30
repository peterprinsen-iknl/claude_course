"""The default question set (app/data/default_questions.json) and loading it on a new database."""

import json
from collections import Counter

import pytest

from app import create_app, importer, qbank
from app.db import get_db
from app.scoring import attempt_totals


def make_app(tmp_path, seed, name="db.sqlite"):
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "t",
            "DATABASE": str(tmp_path / name),
            "CSRF_ENABLED": False,
            "SEED_DEFAULT_QUESTIONS": seed,
            "PASSWORD_HASH_METHOD": "pbkdf2:sha256:1000",
        }
    )


def count(app, sql="SELECT count(*) FROM question WHERE deleted_at IS NULL"):
    with app.app_context():
        return get_db().execute(sql).fetchone()[0]


# --- The data file --------------------------------------------------------------


def test_the_data_file_is_valid_and_complete():
    with open(importer.DEFAULT_QUESTIONS_PATH, encoding="utf-8") as handle:
        data = json.load(handle)
    assert "IWF" in data["source"]
    plan = importer.load_default_plan()  # raises when any question breaks the question bank rules
    assert Counter(i.kind for i in plan.items) == {
        qbank.MULTIPLE_CHOICE: 84,
        qbank.TRUE_FALSE: 13,
        qbank.OPEN: 4,
    }
    assert len({i.key for i in plan.items}) == len(plan.items)  # no duplicates


def test_a_broken_data_file_is_rejected_not_loaded():
    bad = {"source": "x", "questions": [{"source_ref": "Q.1", "kind": "multiple-choice", "text": "T", "options": ["a", "a", "c"], "correct": 1}]}
    with pytest.raises(ValueError, match="Q.1"):
        importer.plan_from_data(bad)
    with pytest.raises(ValueError):
        importer.plan_from_data({"source": "x", "questions": [{"kind": "essay", "text": "T"}]})


def test_open_questions_use_the_plus_entry():
    open_items = [i for i in importer.load_default_plan().items if i.kind == qbank.OPEN]
    assert len(open_items) == 4
    assert all(any(plus for _n, plus in i.content) for i in open_items)  # the open top category, e.g. 110+


# --- Loading it -------------------------------------------------------------------


def test_a_new_database_starts_with_the_default_questions(tmp_path):
    app = make_app(tmp_path, seed=True)
    assert count(app) == 101
    assert count(app, "SELECT count(DISTINCT type) FROM question") == 3
    assert count(app, "SELECT count(*) FROM app_setting WHERE key = 'default_questions_loaded'") == 1


def test_seeding_can_be_switched_off(tmp_path):
    assert count(make_app(tmp_path, seed=False)) == 0


def test_questions_are_loaded_once_and_deleted_ones_stay_deleted(tmp_path):
    app = make_app(tmp_path, seed=True)
    with app.app_context():
        qbank.delete_question(get_db().execute("SELECT id FROM question LIMIT 1").fetchone()["id"])
    restarted = make_app(tmp_path, seed=True)  # the same database, another start
    assert count(restarted) == 100
    assert count(restarted, "SELECT count(*) FROM question") == 101


def test_a_database_filled_by_the_import_command_gets_no_duplicates(tmp_path):
    first = make_app(tmp_path, seed=False)
    with first.app_context():
        importer.apply_plan(importer.load_default_plan())
    again = make_app(tmp_path, seed=True)
    assert count(again, "SELECT count(*) FROM question") == 101


def test_default_questions_are_credited_to_the_import_account(tmp_path):
    app = make_app(tmp_path, seed=True)
    with app.app_context():
        rows = get_db().execute(
            "SELECT DISTINCT e.name, e.status FROM question q JOIN examiner e ON e.id = q.created_by"
        ).fetchall()
    assert [tuple(r) for r in rows] == [("Question import", "removed")]


# --- The bank works in a real exam ----------------------------------------------------


def test_a_candidate_answering_everything_correctly_scores_full_marks(tmp_path):
    app = make_app(tmp_path, seed=True)
    with app.app_context():
        db = get_db()
        db.execute(
            """INSERT INTO invite (id, candidate_name, candidate_email, token, status, created_by, created_at)
               SELECT 'i1', 'Full Marks', 'full@example.com', 'full-marks', 'invited', id, '2026-01-01T00:00:00Z'
                 FROM examiner LIMIT 1"""
        )
    client = app.test_client()
    client.post("/exam/full-marks/start")

    with app.app_context():
        db = get_db()
        rows = db.execute(
            "SELECT question_id, question_version, position FROM attempt_question ORDER BY position"
        ).fetchall()
        assert len(rows) == 101
        for row in rows:
            question = qbank.load_version(row["question_id"], row["question_version"], db)
            if qbank.is_choice(question["kind"]):
                data = {"answer": question["correct_option_id"]}
            else:
                data = {"series": question["series_text"]}
            response = client.post(f"/exam/full-marks/answers/{row['position']}", data=data)
            assert response.status_code == 200, (question["text"], response.get_json())
    assert client.post("/exam/full-marks/submit").status_code == 302

    with app.app_context():
        attempt = get_db().execute("SELECT id FROM exam_attempt").fetchone()["id"]
        totals = attempt_totals(get_db(), attempt)
    assert totals["total"] == totals["max_total"] == 84 + 13 + 4 * 4
    assert totals["passed"] is True
