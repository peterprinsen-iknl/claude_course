"""Administrator: add and remove examiner accounts; examiners set their own password."""

import re
import sqlite3
import uuid
from datetime import timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from . import clock
from .auth import (
    admin_required,
    current_user,
    end_all_sessions,
    hash_password,
    normalize_email,
    password_error,
)
from .db import get_db, transaction
from .mail import MailError, send_mail
from .security import consume_form_token, external_url, hash_token, issue_form_token, new_token, peek_form_token

bp = Blueprint("accounts", __name__)

LINK_VALID_FOR = timedelta(hours=48)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def create_set_password_link(db, examiner_id):
    """Issue a new single-use link; earlier unused links stop working."""
    db.execute("DELETE FROM set_password_link WHERE examiner_id = ? AND used_at IS NULL", (examiner_id,))
    token = new_token()
    now = clock.now()
    db.execute(
        "INSERT INTO set_password_link (id, examiner_id, token_hash, created_at, expires_at) VALUES (?, ?, ?, ?, ?)",
        (str(uuid.uuid4()), examiner_id, hash_token(token), clock.iso(now), clock.iso(now + LINK_VALID_FOR)),
    )
    return token


def send_set_password_email(name, email, token):
    link = external_url("accounts.set_password", token=token)
    send_mail(
        email,
        "Your account for the TCRR referee exam",
        f"Hello {name},\n\n"
        "An account has been created for you to manage the TCRR referee exam.\n"
        f"Set your password using this link (valid for 48 hours, usable once):\n\n{link}\n",
    )


def validate_new_examiner(name, email):
    errors = {}
    if not name.strip():
        errors["name"] = "Enter a name."
    elif len(name.strip()) > 200:
        errors["name"] = "The name can be at most 200 characters."
    if not EMAIL_PATTERN.match(email) or len(email) > 254:
        errors["email"] = "Enter a valid email address."
    return errors


# --- Administrator views ----------------------------------------------------


@bp.get("/examiners")
@admin_required
def examiner_list():
    examiners = get_db().execute(
        "SELECT id, name, email, role, status FROM examiner WHERE status <> 'removed' ORDER BY name COLLATE NOCASE"
    ).fetchall()
    return render_template("examiners.html", examiners=examiners)


@bp.route("/examiners/new", methods=["GET", "POST"])
@admin_required
def examiner_new():
    if request.method == "GET":
        issue_form_token("examiner_new")
        return render_template("examiner_new.html", form={}, errors={}, form_token=peek_form_token("examiner_new"))

    form = {"name": request.form.get("name", ""), "email": request.form.get("email", "")}
    if not consume_form_token("examiner_new", request.form.get("form_token")):
        flash("This form was already submitted.", "info")
        return redirect(url_for("accounts.examiner_list"))

    email = normalize_email(form["email"])
    errors = validate_new_examiner(form["name"], email)
    if not errors:
        try:
            with transaction() as db:
                examiner_id = str(uuid.uuid4())
                db.execute(
                    """INSERT INTO examiner (id, name, email, role, status, created_at)
                       VALUES (?, ?, ?, 'examiner', 'invited', ?)""",
                    (examiner_id, form["name"].strip(), email, clock.iso()),
                )
                token = create_set_password_link(db, examiner_id)
        except sqlite3.IntegrityError:
            # Includes removed accounts: those are never reactivated or reused (EC-2).
            errors["email"] = "This email address is already in use."
    if errors:
        issue_form_token("examiner_new")  # the examiner keeps their input and can retry
        return (
            render_template(
                "examiner_new.html", form=form, errors=errors, form_token=peek_form_token("examiner_new")
            ),
            400,
        )

    try:
        send_set_password_email(form["name"].strip(), email, token)
        flash(f"Examiner added. An email with a link to set a password was sent to {email}.", "success")
    except MailError:
        flash(
            "The examiner was added, but the email could not be sent. "
            "Use 'Resend email' in the list to try again.",
            "error",
        )
    return redirect(url_for("accounts.examiner_list"))


@bp.post("/examiners/<examiner_id>/resend")
@admin_required
def examiner_resend(examiner_id):
    with transaction() as db:
        examiner = db.execute("SELECT * FROM examiner WHERE id = ?", (examiner_id,)).fetchone()
        if examiner is None:
            abort(404)
        if examiner["status"] != "invited":
            flash("This examiner has already set a password or was removed.", "error")
            return redirect(url_for("accounts.examiner_list"))
        token = create_set_password_link(db, examiner_id)  # invalidates the previous link
    try:
        send_set_password_email(examiner["name"], examiner["email"], token)
        flash("The email was sent again with a new link.", "success")
    except MailError:
        flash("The email could not be sent. Try again later.", "error")
    return redirect(url_for("accounts.examiner_list"))


@bp.route("/examiners/<examiner_id>/remove", methods=["GET", "POST"])
@admin_required
def examiner_remove(examiner_id):
    examiner = get_db().execute(
        "SELECT id, name, email, role, status FROM examiner WHERE id = ?", (examiner_id,)
    ).fetchone()
    if examiner is None:
        abort(404)
    if request.method == "GET":
        return render_template("examiner_remove.html", examiner=examiner)

    if examiner["status"] == "removed":
        flash("This examiner was already removed.", "info")  # EC: removing twice is a success
        return redirect(url_for("accounts.examiner_list"))
    if examiner_id == current_user()["id"]:
        flash("You cannot remove your own account.", "error")
        return redirect(url_for("accounts.examiner_list"))

    with transaction() as db:
        if examiner["role"] == "administrator":
            others = db.execute(
                "SELECT count(*) FROM examiner WHERE role = 'administrator' AND status = 'active' AND id <> ?",
                (examiner_id,),
            ).fetchone()[0]
            if others == 0:
                flash("The last administrator cannot be removed.", "error")
                return redirect(url_for("accounts.examiner_list"))
        db.execute(
            "UPDATE examiner SET status = 'removed', removed_at = ?, password_hash = NULL WHERE id = ?",
            (clock.iso(), examiner_id),
        )
        db.execute("DELETE FROM set_password_link WHERE examiner_id = ? AND used_at IS NULL", (examiner_id,))
        end_all_sessions(examiner_id)
    flash(f"{examiner['name']} was removed.", "success")
    return redirect(url_for("accounts.examiner_list"))


# --- Set password (public, via emailed link) --------------------------------


def _find_link(token):
    row = get_db().execute(
        """SELECT l.id, l.examiner_id, l.expires_at, l.used_at, e.name, e.status
             FROM set_password_link l JOIN examiner e ON e.id = l.examiner_id
            WHERE l.token_hash = ?""",
        (hash_token(token),),
    ).fetchone()
    if row is None or row["used_at"] or row["status"] != "invited" or clock.parse(row["expires_at"]) <= clock.now():
        return None
    return row


@bp.route("/set-password/<token>", methods=["GET", "POST"])
def set_password(token):
    link = _find_link(token)
    if link is None:
        return render_template("link_invalid.html"), 410
    if request.method == "GET":
        return render_template("set_password.html", name=link["name"], error=None)

    password = request.form.get("password", "")
    error = password_error(password)
    if not error and password != request.form.get("password_confirm", ""):
        error = "The two passwords are not the same."
    if error:
        return render_template("set_password.html", name=link["name"], error=error), 400

    with transaction() as db:
        link = _find_link(token)  # re-check inside the transaction: the link works once
        if link is None:
            return render_template("link_invalid.html"), 410
        db.execute(
            "UPDATE examiner SET status = 'active', password_hash = ? WHERE id = ?",
            (hash_password(password), link["examiner_id"]),
        )
        db.execute("UPDATE set_password_link SET used_at = ? WHERE id = ?", (clock.iso(), link["id"]))
    flash("Your password is set. You can now log in.", "success")
    return redirect(url_for("auth.login"))
