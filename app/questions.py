"""Question bank pages (specs 001, 002 and 003)."""

import sqlite3

from flask import Blueprint, flash, redirect, render_template, request, url_for

from . import qbank
from .auth import current_user, examiner_required
from .security import consume_form_token, issue_form_token, peek_form_token

bp = Blueprint("questions", __name__)

TITLES = {qbank.MULTIPLE_CHOICE: "multiple-choice", qbank.OPEN: "open"}


def limits():
    return {"question": qbank.QUESTION_MAX, "option": qbank.OPTION_MAX}


def render_form(kind, form, errors, status=200):
    template = render_template(
        "question_form.html",
        kind=kind,
        kind_label=TITLES[kind],
        form=form,
        errors=errors,
        limits=limits(),
        form_token=peek_form_token(f"question_{kind}"),
    )
    return template, status


@bp.get("/questions")
@examiner_required
def question_list():
    return render_template("questions.html", questions=qbank.list_questions(), kind_labels=TITLES)


@bp.route("/questions/multiple-choice/new", methods=["GET", "POST"])
@examiner_required
def new_multiple_choice():
    return _add(qbank.MULTIPLE_CHOICE)


@bp.route("/questions/open/new", methods=["GET", "POST"])
@examiner_required
def new_open():
    return _add(qbank.OPEN)


def _add(kind):
    token_name = f"question_{kind}"
    endpoint = "questions.new_multiple_choice" if kind == qbank.MULTIPLE_CHOICE else "questions.new_open"

    if request.method == "GET":
        # One-time token so a double submit creates a single question.
        issue_form_token(token_name)
        return render_form(kind, {}, {})

    form = {
        "text": request.form.get("question_text", ""),
        "options": [request.form.get(f"option_{i}", "") for i in range(1, qbank.OPTION_COUNT + 1)],
        "correct": request.form.get("correct", ""),
        "series": request.form.get("series", ""),
    }
    if not consume_form_token(token_name, request.form.get("form_token")):
        # Already used (double click) or missing: the question was saved already, or the page is stale.
        flash("This form was already submitted. You can add another question below.", "info")
        return redirect(url_for(endpoint))

    if kind == qbank.MULTIPLE_CHOICE:
        correct = qbank.parse_correct(form["correct"])
        errors = qbank.validate_multiple_choice(form["text"], form["options"], correct)
        content = (form["options"], correct)
    else:
        errors, entries = qbank.validate_open(form["text"], form["series"])
        content = entries

    if not errors:
        try:
            qbank.create_question(kind, form["text"], content, current_user()["id"])
        except sqlite3.IntegrityError:
            errors = {"text": "The question could not be saved. Check your input and try again."}
    if errors:
        # Keep the examiner's input so nothing is lost; a fresh token makes the retry possible.
        issue_form_token(token_name)
        return render_form(kind, form, errors, 400)

    flash("Question saved.", "success")
    return redirect(url_for(endpoint))
