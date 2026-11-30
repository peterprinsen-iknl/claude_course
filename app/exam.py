"""The candidate's side (docs/specs/005-take-the-exam.md).

Everything is reached through the personal invite link; there is no candidate account.
All state lives on the server, so the link resumes on any device. Correct answers are never
sent to the browser.
"""

import json
import random
import uuid

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from . import clock, qbank, scoring
from .db import get_db, transaction
from .series import format_series, parse_series

bp = Blueprint("exam", __name__)


# --- Helpers ---------------------------------------------------------------


def find_invite(token, db=None):
    return (db or get_db()).execute("SELECT * FROM invite WHERE token = ?", (token,)).fetchone()


def message_page(title, message, status=200):
    return render_template("exam_message.html", title=title, message=message), status


def not_valid():
    # Same answer for malformed and unknown links: nothing is revealed about existing invites.
    return message_page("This link is not valid", "Check that you opened the complete link from your invitation email.", 404)


def withdrawn():
    return message_page(
        "Access withdrawn",
        "Your access to this exam has been withdrawn. Contact the examiner if you think this is a mistake.",
        403,
    )


def get_attempt(invite, db=None):
    return (db or get_db()).execute("SELECT * FROM exam_attempt WHERE invite_id = ?", (invite["id"],)).fetchone()


def attempt_questions(attempt_id, db=None):
    """All questions of the attempt in the candidate's order, with whether they are answered."""
    return (db or get_db()).execute(
        """SELECT aq.id, aq.question_id, aq.question_version, aq.position, aq.option_order,
                  a.selected_option_id, a.entries
             FROM attempt_question aq LEFT JOIN answer a ON a.attempt_question_id = aq.id
            WHERE aq.attempt_id = ? ORDER BY aq.position""",
        (attempt_id,),
    ).fetchall()


def is_answered(row):
    return row["selected_option_id"] is not None or row["entries"] is not None


def first_open_position(rows):
    for row in rows:
        if not is_answered(row):
            return row["position"]
    return 1


def active_exam(token):
    """(invite, attempt, error_response). Only a started, not revoked, not submitted exam may be worked on."""
    invite = find_invite(token)
    if invite is None:
        return None, None, not_valid()
    if invite["status"] == "revoked":
        return invite, None, withdrawn()
    if invite["status"] != "started":
        return invite, None, redirect(url_for("exam.welcome", token=token))
    return invite, get_attempt(invite), None


def candidate_view(row):
    """The question as the candidate sees it: no correct answers, options in the candidate's order."""
    question = qbank.load_version(row["question_id"], row["question_version"])
    view = {"kind": question["kind"], "text": question["text"]}
    if qbank.is_choice(question["kind"]):
        by_id = {o["id"]: o for o in question["options"]}
        view["options"] = [
            {"id": option_id, "text": by_id[option_id]["text"], "selected": option_id == row["selected_option_id"]}
            for option_id in json.loads(row["option_order"])
        ]
    else:
        view["series_value"] = format_series([tuple(e) for e in json.loads(row["entries"])]) if row["entries"] else ""
    return view


# --- Welcome and start -------------------------------------------------------


@bp.get("/exam/<token>")
def welcome(token):
    invite = find_invite(token)
    if invite is None:
        return not_valid()
    if invite["status"] == "revoked":
        return withdrawn()
    if invite["status"] == "submitted":
        return submitted_page(invite)
    if invite["status"] == "started":
        rows = attempt_questions(get_attempt(invite)["id"])
        return redirect(url_for("exam.question", token=token, position=first_open_position(rows)))
    count = get_db().execute("SELECT count(*) FROM question WHERE deleted_at IS NULL").fetchone()[0]
    return render_template("exam_welcome.html", invite=invite, question_count=count)


def submitted_page(invite):
    """After submitting: the result once the examiner released it, otherwise a confirmation only."""
    db = get_db()
    attempt = get_attempt(invite, db)
    released = attempt and db.execute(
        "SELECT released_at FROM attempt_result WHERE attempt_id = ?", (attempt["id"],)
    ).fetchone()
    if released and released["released_at"]:
        summary = scoring.attempt_totals(db, attempt["id"])
        return render_template("exam_result.html", invite=invite, summary=summary)
    return message_page("Exam submitted", "Your exam was submitted. The result will follow later.")


@bp.post("/exam/<token>/start")
def start(token):
    invite = find_invite(token)
    if invite is None:
        return not_valid()
    with transaction() as db:
        invite = find_invite(token, db)  # re-read inside the transaction: a double click starts one attempt
        if invite["status"] == "invited":
            questions = db.execute(
                "SELECT id, type, current_version FROM question WHERE deleted_at IS NULL"
            ).fetchall()
            if not questions:
                flash("The exam cannot start yet because it has no questions. Contact the examiner.", "error")
                return redirect(url_for("exam.welcome", token=token))

            attempt_id = str(uuid.uuid4())
            db.execute(
                "INSERT INTO exam_attempt (id, invite_id, started_at) VALUES (?, ?, ?)",
                (attempt_id, invite["id"], clock.iso()),
            )
            order = list(questions)
            shuffler = random.SystemRandom()
            shuffler.shuffle(order)
            for position, question in enumerate(order, start=1):
                option_order = None
                if qbank.is_choice(question["type"]):
                    ids = [
                        r["id"]
                        for r in db.execute(
                            "SELECT id FROM mc_option WHERE question_id = ? AND version = ? ORDER BY position",
                            (question["id"], question["current_version"]),
                        )
                    ]
                    if question["type"] == qbank.MULTIPLE_CHOICE:
                        shuffler.shuffle(ids)  # true/false keeps "True" before "False"
                    option_order = json.dumps(ids)
                db.execute(
                    """INSERT INTO attempt_question (id, attempt_id, question_id, question_version, position, option_order)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (str(uuid.uuid4()), attempt_id, question["id"], question["current_version"], position, option_order),
                )
            db.execute(
                "UPDATE invite SET status = 'started', started_at = ? WHERE id = ?", (clock.iso(), invite["id"])
            )
    return redirect(url_for("exam.welcome", token=token))


# --- Answering -------------------------------------------------------------


def _find_row(rows, position):
    return next((r for r in rows if r["position"] == position), None)


def _render_question(token, rows, row, error=None, status=200, series_override=None):
    view = candidate_view(row)
    if series_override is not None:
        view["series_value"] = series_override
    answered = sum(1 for r in rows if is_answered(r))
    page = render_template(
        "exam_question.html",
        token=token,
        position=row["position"],
        total=len(rows),
        answered=answered,
        question=view,
        questions=[{"position": r["position"], "answered": is_answered(r)} for r in rows],
        error=error,
    )
    return page, status


@bp.get("/exam/<token>/q/<int:position>")
def question(token, position):
    invite, attempt, response = active_exam(token)
    if response:
        return response
    rows = attempt_questions(attempt["id"])
    row = _find_row(rows, position)
    if row is None:
        return redirect(url_for("exam.question", token=token, position=first_open_position(rows)))
    return _render_question(token, rows, row)


def _validate_and_store(db, row, form):
    """Save the answer in `form` for question `row`. Returns an error message or None.

    An empty answer clears the question (it counts as unanswered).
    """
    question = qbank.load_version(row["question_id"], row["question_version"], db)
    if qbank.is_choice(question["kind"]):
        chosen = form.get("answer", "")
        if not chosen:
            db.execute("DELETE FROM answer WHERE attempt_question_id = ?", (row["id"],))
            return None
        if chosen not in {o["id"] for o in question["options"]}:
            return "Choose one of the options shown."
        selected, entries = chosen, None
    else:
        raw = form.get("series", "")
        if not raw.strip():
            db.execute("DELETE FROM answer WHERE attempt_question_id = ?", (row["id"],))
            return None
        parsed, error = parse_series(raw)
        if error:
            return error
        selected, entries = None, json.dumps([[n, int(p)] for n, p in parsed])

    db.execute(
        """INSERT INTO answer (id, attempt_question_id, selected_option_id, entries, updated_at)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT (attempt_question_id) DO UPDATE SET selected_option_id = excluded.selected_option_id,
               entries = excluded.entries, updated_at = excluded.updated_at""",
        (str(uuid.uuid4()), row["id"], selected, entries, clock.iso()),
    )
    return None


def _save(token, position, form):
    """Returns (error_message_or_None, rows, row, early_response). Refuses once access is withdrawn or submitted."""
    with transaction() as db:
        invite = find_invite(token, db)
        if invite is None:
            return None, None, None, "not_valid"
        if invite["status"] != "started":
            return None, None, None, invite["status"]  # revoked / submitted / invited
        attempt = get_attempt(invite, db)
        rows = attempt_questions(attempt["id"], db)
        row = _find_row(rows, position)
        if row is None:
            return None, rows, None, "no_such_question"
        error = _validate_and_store(db, row, form)
    return error, attempt_questions(attempt["id"]), row, None


@bp.post("/exam/<token>/answers/<int:position>")
def save_answer(token, position):
    """Autosave endpoint used by the page script."""
    error, rows, _row, early = _save(token, position, request.form)
    if early == "revoked":
        return jsonify(error="Your access to this exam has been withdrawn."), 403
    if early in ("submitted", "invited"):
        return jsonify(error="This exam is no longer open for changes."), 409
    if early:
        return jsonify(error="This question does not exist."), 404
    if error:
        return jsonify(error=error), 422
    return jsonify(saved=True, answered=sum(1 for r in rows if is_answered(r)), total=len(rows))


@bp.post("/exam/<token>/q/<int:position>")
def save_and_go(token, position):
    """No-script path and navigation: save the answer, then go to the chosen question or the review page."""
    error, rows, row, early = _save(token, position, request.form)
    if early:
        return redirect(url_for("exam.welcome", token=token))
    if error:
        # Stay on this question so nothing the candidate typed is lost.
        series = request.form.get("series")
        return _render_question(token, rows, row, error=error, status=422, series_override=series)

    target = request.form.get("goto", "")
    if target == "review":
        return redirect(url_for("exam.review", token=token))
    if target.isdigit():
        return redirect(url_for("exam.question", token=token, position=int(target)))
    return redirect(url_for("exam.question", token=token, position=position))


# --- Review and submit ---------------------------------------------------------


@bp.get("/exam/<token>/submit")
def review(token):
    invite, attempt, response = active_exam(token)
    if response:
        return response
    rows = attempt_questions(attempt["id"])
    unanswered = [r["position"] for r in rows if not is_answered(r)]
    return render_template("exam_review.html", token=token, total=len(rows), unanswered=unanswered)


@bp.post("/exam/<token>/submit")
def submit(token):
    invite = find_invite(token)
    if invite is None:
        return not_valid()
    with transaction() as db:
        # One outcome wins when a candidate submits while an examiner revokes (spec 004 EC-4).
        invite = find_invite(token, db)
        if invite["status"] == "revoked":
            return withdrawn()
        if invite["status"] == "started":
            now = clock.iso()
            attempt = get_attempt(invite, db)
            db.execute("UPDATE exam_attempt SET submitted_at = ? WHERE id = ?", (now, attempt["id"]))
            db.execute("UPDATE invite SET status = 'submitted', submitted_at = ? WHERE id = ?", (now, invite["id"]))
            scoring.score_attempt(db, attempt["id"])  # same transaction: submitted always means scored
        elif invite["status"] == "invited":
            return redirect(url_for("exam.welcome", token=token))
        # already submitted (double click): nothing more to do
    return redirect(url_for("exam.welcome", token=token))
