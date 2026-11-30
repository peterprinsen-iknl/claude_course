"""Examiners review attempts, override scores, release results and keep an overview
(docs/specs/006-scoring-and-results.md)."""

import csv
import io
import json

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for

from . import clock, qbank
from .auth import current_user, examiner_required
from .db import get_db, transaction
from .scoring import answer_entries, attempt_totals, summarize
from .series import format_series

bp = Blueprint("results", __name__)

NOTE_MAX = 1000

STATUSES = ("invited", "started", "submitted", "revoked")
COLUMNS = [  # (sort key, header)
    ("name", "Name"),
    ("email", "Email"),
    ("status", "Status"),
    ("total", "Total"),
    ("percentage", "Percentage"),
    ("outcome", "Result"),
    ("released", "Released"),
]


# --- Overview ----------------------------------------------------------------


def overview_rows():
    """One row per invite, with scores only for submitted attempts."""
    db = get_db()
    rows = db.execute(
        """SELECT i.id AS invite_id, i.candidate_name, i.candidate_email, i.status,
                  a.id AS attempt_id, r.released_at,
                  (SELECT COALESCE(SUM(COALESCE(s.override_score, s.automatic_score)), 0)
                     FROM question_score s JOIN attempt_question aq ON aq.id = s.attempt_question_id
                    WHERE aq.attempt_id = a.id) AS total,
                  (SELECT COALESCE(SUM(s.max_score), 0)
                     FROM question_score s JOIN attempt_question aq ON aq.id = s.attempt_question_id
                    WHERE aq.attempt_id = a.id) AS max_total
             FROM invite i
             LEFT JOIN exam_attempt a ON a.invite_id = i.id AND a.submitted_at IS NOT NULL
             LEFT JOIN attempt_result r ON r.attempt_id = a.id"""
    ).fetchall()
    result = []
    for row in rows:
        scored = row["attempt_id"] is not None
        summary = summarize(row["total"], row["max_total"]) if scored else None
        result.append(
            {
                "attempt_id": row["attempt_id"],
                "name": row["candidate_name"],
                "email": row["candidate_email"],
                "status": row["status"],
                "total": summary["total"] if summary else None,
                "max_total": summary["max_total"] if summary else None,
                "percentage": summary["percentage"] if summary else None,
                "percentage_text": summary["percentage_text"] if summary else "",
                "passed": summary["passed"] if summary else None,
                "released": bool(row["released_at"]) if scored else None,
            }
        )
    return result


def apply_filters(rows, args):
    status, outcome, released = args.get("status", ""), args.get("outcome", ""), args.get("released", "")
    if status in STATUSES:
        rows = [r for r in rows if r["status"] == status]
    if outcome in ("passed", "failed"):
        rows = [r for r in rows if r["passed"] is (outcome == "passed")]
    if released in ("yes", "no"):
        rows = [r for r in rows if r["released"] is (released == "yes")]
    return rows


def sort_rows(rows, args):
    key = args.get("sort", "")
    descending = args.get("dir") == "desc"
    getters = {
        "name": lambda r: r["name"].lower(),
        "email": lambda r: r["email"],
        "status": lambda r: r["status"],
        "total": lambda r: r["total"],
        "percentage": lambda r: r["percentage"],
        "outcome": lambda r: r["passed"],
        "released": lambda r: r["released"],
    }
    if key not in getters:
        key, descending = "name", False
    getter = getters[key]
    # Rows without a value (not submitted) always go last, in either direction.
    with_value = sorted((r for r in rows if getter(r) is not None), key=getter, reverse=descending)
    without = [r for r in rows if getter(r) is None]
    return with_value + sorted(without, key=lambda r: r["name"].lower())


def outcome_text(row):
    return "" if row["passed"] is None else ("Passed" if row["passed"] else "Failed")


def released_text(row):
    return "" if row["released"] is None else ("Yes" if row["released"] else "No")


def total_text(row):
    return "" if row["total"] is None else f"{row['total']} of {row['max_total']}"


@bp.get("/results")
@examiner_required
def overview():
    rows = sort_rows(apply_filters(overview_rows(), request.args), request.args)
    keep = {k: request.args[k] for k in ("status", "outcome", "released") if request.args.get(k)}
    current_sort, current_dir = request.args.get("sort", "name"), request.args.get("dir", "asc")
    headers = []
    for key, label in COLUMNS:
        next_dir = "desc" if current_sort == key and current_dir == "asc" else "asc"
        headers.append({"label": label, "url": url_for("results.overview", sort=key, dir=next_dir, **keep)})
    return render_template(
        "results.html",
        rows=rows,
        headers=headers,
        filters={k: request.args.get(k, "") for k in ("status", "outcome", "released")},
        statuses=STATUSES,
        export_url=url_for("results.export", sort=current_sort, dir=current_dir, **keep),
        outcome_text=outcome_text,
        released_text=released_text,
        total_text=total_text,
    )


def csv_safe(value):
    """Stop spreadsheets from running a cell as a formula (names are free text)."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@bp.get("/results.csv")
@examiner_required
def export():
    rows = sort_rows(apply_filters(overview_rows(), request.args), request.args)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([label for _key, label in COLUMNS])
    for row in rows:
        writer.writerow(
            [
                csv_safe(row["name"]),
                csv_safe(row["email"]),
                row["status"],
                total_text(row),
                row["percentage_text"],
                outcome_text(row),
                released_text(row),
            ]
        )
    response = Response(buffer.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = 'attachment; filename="results.csv"'
    response.headers["Cache-Control"] = "no-store"
    return response


# --- Review one attempt ------------------------------------------------------


def load_attempt(db, attempt_id):
    attempt = db.execute(
        """SELECT a.id, a.submitted_at, i.candidate_name, i.candidate_email, r.released_at
             FROM exam_attempt a JOIN invite i ON i.id = a.invite_id
             LEFT JOIN attempt_result r ON r.attempt_id = a.id
            WHERE a.id = ?""",
        (attempt_id,),
    ).fetchone()
    if attempt is None or attempt["submitted_at"] is None:
        abort(404)
    return attempt


def review_items(db, attempt_id):
    rows = db.execute(
        """SELECT aq.id, aq.question_id, aq.question_version, aq.position, a.selected_option_id, a.entries,
                  s.max_score, s.automatic_score, s.override_score, s.override_note, s.revision, s.overridden_at,
                  e.name AS overridden_by_name
             FROM attempt_question aq
             JOIN question_score s ON s.attempt_question_id = aq.id
             LEFT JOIN answer a ON a.attempt_question_id = aq.id
             LEFT JOIN examiner e ON e.id = s.overridden_by
            WHERE aq.attempt_id = ? ORDER BY aq.position""",
        (attempt_id,),
    ).fetchall()
    items = []
    for row in rows:
        question = qbank.load_version(row["question_id"], row["question_version"], db)
        if question["kind"] == qbank.MULTIPLE_CHOICE:
            by_id = {o["id"]: o["text"] for o in question["options"]}
            given = by_id.get(row["selected_option_id"], "")
            correct = by_id[question["correct_option_id"]]
        else:
            given = format_series(answer_entries(row["entries"]))
            correct = question["series_text"]
        items.append(
            {
                "id": row["id"],
                "position": row["position"],
                "text": question["text"],
                "version": row["question_version"],
                "given": given or None,
                "correct": correct,
                "max_score": row["max_score"],
                "automatic": row["automatic_score"],
                "override": row["override_score"],
                "note": row["override_note"],
                "revision": row["revision"],
                "overridden_by": row["overridden_by_name"],
                "final": row["override_score"] if row["override_score"] is not None else row["automatic_score"],
            }
        )
    return items


@bp.get("/results/<attempt_id>")
@examiner_required
def review(attempt_id):
    db = get_db()
    attempt = load_attempt(db, attempt_id)
    return render_template(
        "result_review.html",
        attempt=attempt,
        items=review_items(db, attempt_id),
        summary=attempt_totals(db, attempt_id),
        released=bool(attempt["released_at"]),
        errors={},
        form={},
        note_max=NOTE_MAX,
    )


def _review_with_error(db, attempt_id, item_id, errors, form):
    attempt = load_attempt(db, attempt_id)
    return (
        render_template(
            "result_review.html",
            attempt=attempt,
            items=review_items(db, attempt_id),
            summary=attempt_totals(db, attempt_id),
            released=bool(attempt["released_at"]),
            errors={item_id: errors},
            form={item_id: form},
            note_max=NOTE_MAX,
        ),
        400,
    )


@bp.post("/results/<attempt_id>/questions/<item_id>/override")
@examiner_required
def override(attempt_id, item_id):
    form = {
        "score": request.form.get("score", "").strip(),
        "note": request.form.get("note", ""),
        "revision": request.form.get("revision", ""),
        "confirm": request.form.get("confirm_released", ""),
    }
    with transaction() as db:
        attempt = load_attempt(db, attempt_id)
        score_row = db.execute(
            """SELECT s.id, s.max_score, s.revision FROM question_score s
                 JOIN attempt_question aq ON aq.id = s.attempt_question_id
                WHERE s.attempt_question_id = ? AND aq.attempt_id = ?""",
            (item_id, attempt_id),
        ).fetchone()
        if score_row is None:
            abort(404)

        errors = []
        try:
            new_score = int(form["score"])
        except ValueError:
            new_score = None
            errors.append(f"Enter a whole number from 0 to {score_row['max_score']}.")
        else:
            if not 0 <= new_score <= score_row["max_score"]:
                errors.append(f"The score must be between 0 and {score_row['max_score']}.")
        if not form["note"].strip():
            errors.append("Add a note explaining the override.")
        elif len(form["note"]) > NOTE_MAX:
            errors.append(f"The note can be at most {NOTE_MAX} characters.")
        if attempt["released_at"] and form["confirm"] != "1":
            errors.append("This result was already released. Confirm that the candidate will see the changed result.")
        if str(score_row["revision"]) != form["revision"]:
            errors.append("This score was changed by someone else in the meantime. Review the current score and try again.")
        if errors:
            return _review_with_error(db, attempt_id, item_id, errors, form)

        db.execute(
            """UPDATE question_score SET override_score = ?, override_note = ?, overridden_by = ?,
                      overridden_at = ?, revision = revision + 1 WHERE id = ?""",
            (new_score, form["note"].strip(), current_user()["id"], clock.iso(), score_row["id"]),
        )
    flash("Score overridden.", "success")
    return redirect(url_for("results.review", attempt_id=attempt_id))


@bp.post("/results/<attempt_id>/questions/<item_id>/override/remove")
@examiner_required
def remove_override(attempt_id, item_id):
    with transaction() as db:
        load_attempt(db, attempt_id)
        updated = db.execute(
            """UPDATE question_score SET override_score = NULL, override_note = NULL, overridden_by = NULL,
                      overridden_at = NULL, revision = revision + 1
                WHERE attempt_question_id = ? AND override_score IS NOT NULL
                  AND attempt_question_id IN (SELECT id FROM attempt_question WHERE attempt_id = ?)""",
            (item_id, attempt_id),
        ).rowcount
    flash("Override removed; the automatic score applies again." if updated else "There was no override.", "success" if updated else "info")
    return redirect(url_for("results.review", attempt_id=attempt_id))


# --- Release -------------------------------------------------------------------


@bp.post("/results/<attempt_id>/release")
@examiner_required
def release(attempt_id):
    with transaction() as db:
        attempt = load_attempt(db, attempt_id)
        if attempt["released_at"]:
            flash("The result was already released.", "info")  # double click: released once
        else:
            db.execute(
                "UPDATE attempt_result SET released_at = ?, released_by = ? WHERE attempt_id = ?",
                (clock.iso(), current_user()["id"], attempt_id),
            )
            flash(f"The result is released. {attempt['candidate_name']} can now see it.", "success")
    return redirect(url_for("results.review", attempt_id=attempt_id))


@bp.post("/results/<attempt_id>/unrelease")
@examiner_required
def unrelease(attempt_id):
    with transaction() as db:
        load_attempt(db, attempt_id)
        db.execute("UPDATE attempt_result SET released_at = NULL, released_by = NULL WHERE attempt_id = ?", (attempt_id,))
    flash("The release was withdrawn. The candidate no longer sees the result.", "success")
    return redirect(url_for("results.review", attempt_id=attempt_id))
