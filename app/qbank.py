"""The question bank: validation and storage of versioned questions (specs 001, 002, 003)."""

import uuid

from . import clock
from .db import get_db, transaction
from .series import OPEN_QUESTION_POINTS, format_series, parse_series

MULTIPLE_CHOICE = "multiple-choice"
OPEN = "open-number-series"

QUESTION_MAX = 500
OPTION_MAX = 200
OPTION_COUNT = 3
MULTIPLE_CHOICE_POINTS = 1


def max_score(kind):
    return MULTIPLE_CHOICE_POINTS if kind == MULTIPLE_CHOICE else OPEN_QUESTION_POINTS


# --- Validation: each returns ({field: message}, cleaned_value) ----------------


def validate_text(text):
    if not text.strip():
        return "Enter the question text."
    if len(text) > QUESTION_MAX:
        return f"The question text can be at most {QUESTION_MAX} characters."
    return None


def validate_multiple_choice(text, options, correct):
    """options: list of 3 strings; correct: int or None. Returns {field: message}."""
    errors = {}
    problem = validate_text(text)
    if problem:
        errors["text"] = problem

    seen = {}
    for i, option in enumerate(options, start=1):
        field = f"option_{i}"
        if not option.strip():
            errors[field] = f"Enter the text of option {i}."
        elif len(option) > OPTION_MAX:
            errors[field] = f"Option {i} can be at most {OPTION_MAX} characters."
        elif option.strip() in seen:
            errors[field] = f"Options must be different: option {i} is the same as option {seen[option.strip()]}."
        else:
            seen[option.strip()] = i

    if correct not in range(1, OPTION_COUNT + 1):
        errors["correct"] = "Mark exactly one option as correct."
    return errors


def validate_open(text, series_raw):
    """Returns ({field: message}, entries)."""
    errors = {}
    problem = validate_text(text)
    if problem:
        errors["text"] = problem
    entries, series_problem = parse_series(series_raw)
    if series_problem:
        errors["series"] = series_problem
    return errors, entries


def parse_correct(raw):
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


# --- Writing ---------------------------------------------------------------


def _insert_version(db, question_id, version, kind, text, content, created_by):
    db.execute(
        "INSERT INTO question_version (question_id, version, text, created_at, created_by) VALUES (?, ?, ?, ?, ?)",
        (question_id, version, text.strip(), clock.iso(), created_by),
    )
    if kind == MULTIPLE_CHOICE:
        options, correct = content
        for position, option in enumerate(options, start=1):
            db.execute(
                """INSERT INTO mc_option (id, question_id, version, text, is_correct, position)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (str(uuid.uuid4()), question_id, version, option.strip(), int(position == correct), position),
            )
    else:
        for position, (number, plus) in enumerate(content, start=1):
            db.execute(
                """INSERT INTO series_entry (id, question_id, version, number, has_plus, position)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (str(uuid.uuid4()), question_id, version, number, int(plus), position),
            )


def create_question(kind, text, content, created_by):
    """content: (options, correct) for multiple-choice, list of (number, plus) for open."""
    question_id = str(uuid.uuid4())
    with transaction() as db:  # no partial question is ever stored
        db.execute(
            "INSERT INTO question (id, type, current_version, created_at, created_by) VALUES (?, ?, 1, ?, ?)",
            (question_id, kind, clock.iso(), created_by),
        )
        _insert_version(db, question_id, 1, kind, text, content, created_by)
    return question_id


# --- Reading ---------------------------------------------------------------


def load_version(question_id, version, db=None):
    """A question as it was at `version`:
    {id, version, kind, text, max_score, options: [...], correct_option_id} or {..., series: [...]}.
    """
    db = db or get_db()
    row = db.execute(
        """SELECT q.id, q.type, v.version, v.text
             FROM question q JOIN question_version v ON v.question_id = q.id
            WHERE q.id = ? AND v.version = ?""",
        (question_id, version),
    ).fetchone()
    if row is None:
        return None
    question = {
        "id": row["id"],
        "version": row["version"],
        "kind": row["type"],
        "text": row["text"],
        "max_score": max_score(row["type"]),
    }
    if row["type"] == MULTIPLE_CHOICE:
        options = db.execute(
            "SELECT id, text, is_correct, position FROM mc_option WHERE question_id = ? AND version = ? ORDER BY position",
            (question_id, version),
        ).fetchall()
        question["options"] = [dict(o) for o in options]
        question["correct_option_id"] = next(o["id"] for o in options if o["is_correct"])
    else:
        entries = db.execute(
            "SELECT number, has_plus FROM series_entry WHERE question_id = ? AND version = ? ORDER BY position",
            (question_id, version),
        ).fetchall()
        question["series"] = [(e["number"], bool(e["has_plus"])) for e in entries]
        question["series_text"] = format_series(question["series"])
    return question


def load_current(question_id, db=None):
    db = db or get_db()
    row = db.execute(
        "SELECT current_version FROM question WHERE id = ? AND deleted_at IS NULL", (question_id,)
    ).fetchone()
    return load_version(question_id, row["current_version"], db) if row else None


def list_questions():
    return get_db().execute(
        """SELECT q.id, q.type, q.current_version, v.text, e.name AS created_by_name
             FROM question q
             JOIN question_version v ON v.question_id = q.id AND v.version = q.current_version
             JOIN examiner e ON e.id = q.created_by
            WHERE q.deleted_at IS NULL
            ORDER BY q.created_at DESC, q.id"""
    ).fetchall()
