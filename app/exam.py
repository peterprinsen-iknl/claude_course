"""The candidate's side: everything is reached through the personal invite link (no account)."""

from flask import Blueprint, render_template

from .db import get_db

bp = Blueprint("exam", __name__)


def find_invite(token):
    return get_db().execute("SELECT * FROM invite WHERE token = ?", (token,)).fetchone()


@bp.get("/exam/<token>")
def welcome(token):
    invite = find_invite(token)
    if invite is None:
        # Same answer for malformed and unknown links: nothing is revealed about existing invites.
        return render_template("exam_message.html", title="This link is not valid", message="Check that you opened the complete link from your invitation email."), 404
    if invite["status"] == "revoked":
        return render_template("exam_message.html", title="Access withdrawn", message="Your access to this exam has been withdrawn. Contact the examiner if you think this is a mistake."), 403
    if invite["status"] == "submitted":
        return render_template("exam_message.html", title="Exam submitted", message="Your exam was submitted. The result will follow later.")
    return render_template("exam_message.html", title="Welcome", message=f"Hello {invite['candidate_name']}.")
