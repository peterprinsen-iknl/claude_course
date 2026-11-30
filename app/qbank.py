"""The question bank: validation and storage of versioned questions (specs 001, 002, 003)."""

import uuid

from . import clock
from .db import get_db, transaction
from .series import OPEN_QUESTION_POINTS, format_series, parse_series

MULTIPLE_CHOICE = "multiple-choice"
TRUE_FALSE = "true-false"
OPEN = "open-number-series"

QUESTION_MAX = 500
OPTION_MAX = 400
OPTION_COUNT = 3
MULTIPLE_CHOICE_POINTS = 1  # also true/false

# Questions the candidate answers by choosing one option (true/false is a choice between "True" and "False").
CHOICE_KINDS = (MULTIPLE_CHOICE, TRUE_FALSE)
TRUE_FALSE_OPTIONS = ("True", "False")


def is_choice(kind):
    return kind in CHOICE_KINDS


def max_score(kind):
    return OPEN_QUESTION_POINTS if kind == OPEN else MULTIPLE_CHOICE_POINTS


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


def validate_true_false(text, correct):
    """correct: "true" or "false" (or anything else, which is an error)."""
    errors = {}
    problem = validate_text(text)
    if problem:
        errors["text"] = problem
    if correct not in ("true", "false"):
        errors["correct"] = "Mark the statement as true or false."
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
    elif kind == TRUE_FALSE:
        # content: True when the statement is true. Always two options, "True" first.
        for position, option in enumerate(TRUE_FALSE_OPTIONS, start=1):
            db.execute(
                """INSERT INTO mc_option (id, question_id, version, text, is_correct, position)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (str(uuid.uuid4()), question_id, version, option, int((position == 1) == bool(content)), position),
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
    if is_choice(row["type"]):
        options = db.execute(
            "SELECT id, text, is_correct, position FROM mc_option WHERE question_id = ? AND version = ? ORDER BY position",
            (question_id, version),
        ).fetchall()
        question["options"] = [dict(o) for o in options]
        question["correct_option_id"] = next(o["id"] for o in options if o["is_correct"])
        if row["type"] == TRUE_FALSE:
            question["correct_value"] = bool(next(o["is_correct"] for o in options if o["position"] == 1))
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


# --- Editing and deleting (spec 003) -------------------------------------------


class VersionConflict(Exception):
    """The question was changed by someone else after the edit form was opened."""

    def __init__(self, current_version):
        super().__init__(f"question is at version {current_version}")
        self.current_version = current_version


def content_of(question):
    """Comparable content of a loaded question: what an edit may change."""
    if question["kind"] == TRUE_FALSE:
        return (question["text"], question["correct_value"])
    if question["kind"] == MULTIPLE_CHOICE:
        texts = [o["text"] for o in question["options"]]
        correct = next(o["position"] for o in question["options"] if o["is_correct"])
        return (question["text"], texts, correct)
    return (question["text"], list(question["series"]))


def update_question(question_id, base_version, text, content, edited_by):
    """Save an edit as a new version. Returns "updated", or "unchanged" when nothing differs.

    Earlier versions are never touched: answers already given keep the version they were given.
    Raises VersionConflict when the question moved on since `base_version`.
    """
    with transaction() as db:
        row = db.execute(
            "SELECT type, current_version FROM question WHERE id = ? AND deleted_at IS NULL", (question_id,)
        ).fetchone()
        if row is None:
            raise LookupError(question_id)
        if row["current_version"] != base_version:
            raise VersionConflict(row["current_version"])

        current = load_version(question_id, base_version, db)
        if row["type"] == MULTIPLE_CHOICE:
            options, correct = content
            new_content = (text.strip(), [o.strip() for o in options], correct)
        elif row["type"] == TRUE_FALSE:
            new_content = (text.strip(), bool(content))
        else:
            new_content = (text.strip(), list(content))
        if new_content == content_of(current):
            return "unchanged"

        version = base_version + 1
        _insert_version(db, question_id, version, row["type"], text, content, edited_by)
        db.execute("UPDATE question SET current_version = ? WHERE id = ?", (version, question_id))
    return "updated"


def answered_count(question_id, db=None):
    """How many candidates answered this question (in any version, in progress or submitted)."""
    return (db or get_db()).execute(
        """SELECT count(*) FROM answer a JOIN attempt_question aq ON aq.id = a.attempt_question_id
            WHERE aq.question_id = ?""",
        (question_id,),
    ).fetchone()[0]


def delete_question(question_id):
    """Soft delete: the question leaves the bank and new exams, its versions stay for answers and results.

    Returns False when it did not exist or was already deleted (callers treat that as success).
    """
    with transaction() as db:
        return (
            db.execute(
                "UPDATE question SET deleted_at = ? WHERE id = ? AND deleted_at IS NULL", (clock.iso(), question_id)
            ).rowcount
            == 1
        )


def question_exists(question_id):
    return get_db().execute("SELECT 1 FROM question WHERE id = ?", (question_id,)).fetchone() is not None
