"""Placeholder authentication.

Real examiner login and roles are specified in docs/specs/007-examiner-login-and-accounts.md
and not implemented yet. Everything that needs to know who is acting goes through
current_user(), so replacing this module is the only change needed later.
"""

from functools import wraps

from flask import Blueprint, abort, redirect, session, url_for

# Stable id for the placeholder examiner (stands in for Examiner.id).
DEV_EXAMINER_ID = "00000000-0000-0000-0000-000000000001"

ROLES = ("examiner", "administrator", "candidate")


def current_user():
    """Return {'id', 'role'} for the acting user, or None when nobody is logged in."""
    role = session.get("role")
    if role not in ROLES:
        return None
    return {"id": DEV_EXAMINER_ID, "role": role}


def examiner_required(view):
    """Only examiners (and administrators, who are examiners with extra rights) may pass."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None or user["role"] not in ("examiner", "administrator"):
            abort(403)
        return view(*args, **kwargs)

    return wrapped


dev_bp = Blueprint("dev_auth", __name__, url_prefix="/dev")


@dev_bp.get("/login/<role>")
def dev_login(role):
    if role not in ROLES:
        abort(404)
    session["role"] = role
    return redirect(url_for("questions.new_multiple_choice"))


@dev_bp.get("/logout")
def dev_logout():
    session.clear()
    return redirect(url_for("questions.new_multiple_choice"))
