"""Examiners invite candidates and revoke access (docs/specs/004-invite-and-revoke-candidates.md)."""

import sqlite3
import uuid

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from . import clock
from .accounts import EMAIL_PATTERN
from .auth import current_user, examiner_required, normalize_email
from .db import get_db, transaction
from .mail import MailError, send_mail
from .security import consume_form_token, external_url, issue_form_token, new_token, peek_form_token

bp = Blueprint("invites", __name__)

ACTIVE = ("invited", "started")


def send_invite_email(name, email, token):
    link = external_url("exam.welcome", token=token)
    send_mail(
        email,
        "Your invitation for the TCRR referee exam",
        f"Hello {name},\n\n"
        "You are invited to take the online exam on the IWF Technical Competition Rules and Regulations (TCRR).\n"
        "You have one attempt and there is no time limit. Your answers are saved automatically, so you can "
        "close the page and continue later with the same link.\n\n"
        f"Open your exam here:\n{link}\n\n"
        "Do not share this link: it is personal.\n",
    )


@bp.get("/invites")
@examiner_required
def invite_list():
    invites = get_db().execute(
        """SELECT i.id, i.candidate_name, i.candidate_email, i.token, i.status, i.created_at, e.name AS created_by_name
             FROM invite i JOIN examiner e ON e.id = i.created_by
            ORDER BY i.created_at DESC, i.id"""
    ).fetchall()
    # The personal link of an active invite, so an examiner can open it to test the candidate's view.
    links = {
        i["id"]: external_url("exam.welcome", token=i["token"]) for i in invites if i["status"] in ACTIVE
    }
    return render_template("invites.html", invites=invites, links=links)


@bp.route("/invites/new", methods=["GET", "POST"])
@examiner_required
def invite_new():
    if request.method == "GET":
        issue_form_token("invite_new")
        return render_template("invite_new.html", form={}, errors={}, form_token=peek_form_token("invite_new"))

    form = {"name": request.form.get("name", ""), "email": request.form.get("email", "")}
    if not consume_form_token("invite_new", request.form.get("form_token")):
        flash("This form was already submitted.", "info")
        return redirect(url_for("invites.invite_list"))

    email = normalize_email(form["email"])
    errors = {}
    if not form["name"].strip():
        errors["name"] = "Enter the candidate's name."
    elif len(form["name"].strip()) > 200:
        errors["name"] = "The name can be at most 200 characters."
    if not EMAIL_PATTERN.match(email) or len(email) > 254:
        errors["email"] = "Enter a valid email address."

    token = new_token()
    if not errors:
        try:
            with transaction() as db:
                db.execute(
                    """INSERT INTO invite (id, candidate_name, candidate_email, token, status, created_by, created_at)
                       VALUES (?, ?, ?, ?, 'invited', ?, ?)""",
                    (str(uuid.uuid4()), form["name"].strip(), email, token, current_user()["id"], clock.iso()),
                )
        except sqlite3.IntegrityError:
            errors["email"] = "This email address already has an active invite."
    if errors:
        issue_form_token("invite_new")  # the examiner keeps their input and can retry
        return (
            render_template("invite_new.html", form=form, errors=errors, form_token=peek_form_token("invite_new")),
            400,
        )

    try:
        send_invite_email(form["name"].strip(), email, token)
        flash(f"Invite sent to {email}. Its personal link is shown in the list, so you can open it to test.", "success")
    except MailError:
        flash(
            "The invite was created, but the email could not be sent. Use 'Resend email' in the list to try again.",
            "error",
        )
    return redirect(url_for("invites.invite_list"))


@bp.post("/invites/<invite_id>/resend")
@examiner_required
def invite_resend(invite_id):
    invite = get_db().execute("SELECT * FROM invite WHERE id = ?", (invite_id,)).fetchone()
    if invite is None:
        abort(404)
    if invite["status"] not in ACTIVE:
        flash("Only active invites can be sent again.", "error")
        return redirect(url_for("invites.invite_list"))
    try:
        send_invite_email(invite["candidate_name"], invite["candidate_email"], invite["token"])  # same link
        flash(f"The invite was sent again to {invite['candidate_email']}.", "success")
    except MailError:
        flash("The email could not be sent. Try again later.", "error")
    return redirect(url_for("invites.invite_list"))


@bp.route("/invites/<invite_id>/revoke", methods=["GET", "POST"])
@examiner_required
def invite_revoke(invite_id):
    invite = get_db().execute("SELECT * FROM invite WHERE id = ?", (invite_id,)).fetchone()
    if invite is None:
        abort(404)
    if request.method == "GET":
        return render_template("invite_revoke.html", invite=invite)

    with transaction() as db:
        # Re-read inside the transaction: a candidate may submit at the same moment (one outcome wins).
        invite = db.execute("SELECT status FROM invite WHERE id = ?", (invite_id,)).fetchone()
        if invite["status"] == "submitted":
            flash("This exam was already submitted, so access can no longer be revoked.", "error")
        elif invite["status"] == "revoked":
            flash("Access was already revoked.", "info")
        else:
            db.execute(
                "UPDATE invite SET status = 'revoked', revoked_at = ? WHERE id = ?", (clock.iso(), invite_id)
            )
            flash("Access revoked.", "success")
    return redirect(url_for("invites.invite_list"))
