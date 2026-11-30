"""Add a multiple-choice question (docs/specs/001-add-multiple-choice-question.md)."""

import secrets
import sqlite3
import uuid

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from .auth import current_user, examiner_required
from .db import transaction

bp = Blueprint("questions", __name__)

QUESTION_MAX = 500
OPTION_MAX = 200
OPTION_COUNT = 3


def validate(question_text, options, correct):
    """Return {field: message}; empty when valid. Fields: text, option_1..3, correct."""
    errors = {}

    if not question_text.strip():
        errors["text"] = "Enter the question text."
    elif len(question_text) > QUESTION_MAX:
        errors["text"] = f"The question text can be at most {QUESTION_MAX} characters."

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


def parse_correct(raw):
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def insert_question(question_text, options, correct, created_by):
    question_id = str(uuid.uuid4())
    with transaction() as db:  # one transaction: no partial question is stored
        db.execute(
            "INSERT INTO question (id, type, text, created_by) VALUES (?, 'multiple-choice', ?, ?)",
            (question_id, question_text.strip(), created_by),
        )
        for position, option in enumerate(options, start=1):
            db.execute(
                "INSERT INTO answer_option (id, question_id, text, is_correct, position) VALUES (?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), question_id, option.strip(), int(position == correct), position),
            )
    return question_id


@bp.route("/questions/multiple-choice/new", methods=["GET", "POST"])
@examiner_required
def new_multiple_choice():
    if request.method == "GET":
        # One-time token so a double submit creates a single question (EC-2).
        session["form_token"] = secrets.token_hex(16)
        return render_template("new_multiple_choice.html", form={}, errors={}, limits=limits())

    form = {
        "text": request.form.get("question_text", ""),
        "options": [request.form.get(f"option_{i}", "") for i in range(1, OPTION_COUNT + 1)],
        "correct": request.form.get("correct", ""),
    }
    token = request.form.get("form_token", "")
    expected = session.get("form_token")

    if not expected or not secrets.compare_digest(token, expected):
        # Token already used (double click) or missing: the question was already saved, or the page is stale.
        flash("This form was already submitted. You can add another question below.", "info")
        return redirect(url_for("questions.new_multiple_choice"))

    errors = validate(form["text"], form["options"], parse_correct(form["correct"]))
    if errors:
        # Keep the examiner's input so nothing is lost (EC-4); the token stays valid for the retry.
        return render_template("new_multiple_choice.html", form=form, errors=errors, limits=limits()), 400

    try:
        insert_question(form["text"], form["options"], parse_correct(form["correct"]), current_user()["id"])
    except sqlite3.IntegrityError:
        errors = {"text": "The question could not be saved. Check your input and try again."}
        return render_template("new_multiple_choice.html", form=form, errors=errors, limits=limits()), 400

    session.pop("form_token", None)
    flash("Question saved.", "success")
    return redirect(url_for("questions.new_multiple_choice"))


def limits():
    return {"question": QUESTION_MAX, "option": OPTION_MAX}
