"""Question bank pages (specs 001, 002 and 003)."""

import sqlite3

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from . import qbank
from .auth import current_user, examiner_required
from .security import consume_form_token, issue_form_token, peek_form_token

bp = Blueprint("questions", __name__)

TITLES = {qbank.MULTIPLE_CHOICE: "multiple-choice", qbank.TRUE_FALSE: "true/false", qbank.OPEN: "open"}


def limits():
    return {"question": qbank.QUESTION_MAX, "option": qbank.OPTION_MAX}


def render_form(kind, form, errors, token_name, status=200, **extra):
    page = render_template(
        "question_form.html",
        kind=kind,
        kind_label=TITLES[kind],
        form=form,
        errors=errors,
        limits=limits(),
        form_token=peek_form_token(token_name),
        mode=extra.pop("mode", "add"),
        **extra,
    )
    return page, status


def read_form(request_form):
    return {
        "text": request_form.get("question_text", ""),
        "options": [request_form.get(f"option_{i}", "") for i in range(1, qbank.OPTION_COUNT + 1)],
        "correct": request_form.get("correct", ""),
        "series": request_form.get("series", ""),
    }


def validate_form(kind, form):
    """Returns (errors, content) for the submitted fields of the given question type."""
    if kind == qbank.TRUE_FALSE:
        return qbank.validate_true_false(form["text"], form["correct"]), form["correct"] == "true"
    if kind == qbank.MULTIPLE_CHOICE:
        correct = qbank.parse_correct(form["correct"])
        return qbank.validate_multiple_choice(form["text"], form["options"], correct), (form["options"], correct)
    errors, entries = qbank.validate_open(form["text"], form["series"])
    return errors, entries


@bp.get("/questions")
@examiner_required
def question_list():
    return render_template("questions.html", questions=qbank.list_questions(), kind_labels=TITLES)


# --- Add (specs 001 and 002) ----------------------------------------------------


@bp.route("/questions/multiple-choice/new", methods=["GET", "POST"])
@examiner_required
def new_multiple_choice():
    return _add(qbank.MULTIPLE_CHOICE)


@bp.route("/questions/true-false/new", methods=["GET", "POST"])
@examiner_required
def new_true_false():
    return _add(qbank.TRUE_FALSE)


@bp.route("/questions/open/new", methods=["GET", "POST"])
@examiner_required
def new_open():
    return _add(qbank.OPEN)


def _add(kind):
    token_name = f"question_{kind}"
    endpoint = {
        qbank.MULTIPLE_CHOICE: "questions.new_multiple_choice",
        qbank.TRUE_FALSE: "questions.new_true_false",
        qbank.OPEN: "questions.new_open",
    }[kind]

    if request.method == "GET":
        # One-time token so a double submit creates a single question.
        issue_form_token(token_name)
        return render_form(kind, {}, {}, token_name)

    form = read_form(request.form)
    if not consume_form_token(token_name, request.form.get("form_token")):
        # Already used (double click) or missing: the question was saved already, or the page is stale.
        flash("This form was already submitted. You can add another question below.", "info")
        return redirect(url_for(endpoint))

    errors, content = validate_form(kind, form)
    if not errors:
        try:
            qbank.create_question(kind, form["text"], content, current_user()["id"])
        except sqlite3.IntegrityError:
            errors = {"text": "The question could not be saved. Check your input and try again."}
    if errors:
        # Keep the examiner's input so nothing is lost; a fresh token makes the retry possible.
        issue_form_token(token_name)
        return render_form(kind, form, errors, token_name, 400)

    flash("Question saved.", "success")
    return redirect(url_for(endpoint))


# --- Edit and delete (spec 003) --------------------------------------------------


def form_from_question(question):
    if question["kind"] == qbank.TRUE_FALSE:
        return {"text": question["text"], "correct": "true" if question["correct_value"] else "false"}
    if question["kind"] == qbank.MULTIPLE_CHOICE:
        correct = next(o["position"] for o in question["options"] if o["is_correct"])
        return {"text": question["text"], "options": [o["text"] for o in question["options"]], "correct": str(correct)}
    return {"text": question["text"], "series": question["series_text"]}


@bp.route("/questions/<question_id>/edit", methods=["GET", "POST"])
@examiner_required
def edit(question_id):
    question = qbank.load_current(question_id)
    if question is None:
        abort(404)
    kind = question["kind"]  # the type is fixed: it comes from the stored question, never from the request
    token_name = f"question_edit_{question_id}"
    answered = qbank.answered_count(question_id)

    if request.method == "GET":
        issue_form_token(token_name)
        return render_form(
            kind, form_from_question(question), {}, token_name, mode="edit",
            base_version=question["version"], answered=answered,
        )

    form = read_form(request.form)
    try:
        base_version = int(request.form.get("base_version", ""))
    except ValueError:
        abort(400, "The form is incomplete. Open the question again and retry.")

    if not consume_form_token(token_name, request.form.get("form_token")):
        flash("This form was already submitted.", "info")  # double click: applied once
        return redirect(url_for("questions.question_list"))

    errors, content = validate_form(kind, form)
    if not errors:
        try:
            outcome = qbank.update_question(question_id, base_version, form["text"], content, current_user()["id"])
        except qbank.VersionConflict as conflict:
            errors = {
                "general": f"This question was changed by someone else (it is now at version {conflict.current_version}). "
                "Your input is kept below. Open the question again to see the current version, then apply your changes."
            }
        except LookupError:
            abort(404)  # deleted in the meantime
        except sqlite3.IntegrityError:
            errors = {"general": "The question could not be saved. Check your input and try again."}
    if errors:
        issue_form_token(token_name)
        return render_form(
            kind, form, errors, token_name, 400, mode="edit", base_version=base_version, answered=answered
        )

    flash(
        "Question saved as a new version. It applies to exams that start from now on."
        if outcome == "updated"
        else "No changes were made.",
        "success" if outcome == "updated" else "info",
    )
    return redirect(url_for("questions.question_list"))


@bp.route("/questions/<question_id>/delete", methods=["GET", "POST"])
@examiner_required
def delete(question_id):
    if request.method == "POST":
        if not qbank.question_exists(question_id):
            abort(404)
        if qbank.delete_question(question_id):
            flash("Question deleted. Answers and results that already exist are kept.", "success")
        else:
            flash("This question was already deleted.", "info")  # deleting twice is a success
        return redirect(url_for("questions.question_list"))

    question = qbank.load_current(question_id)
    if question is None:
        abort(404)
    return render_template("question_delete.html", question=question, answered=qbank.answered_count(question_id))
