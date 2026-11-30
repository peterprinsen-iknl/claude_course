"""Examiner login, sessions and access control (docs/specs/007-examiner-login-and-accounts.md).

Candidates never have an account; they only use their invite link (see exam.py).
"""

from datetime import timedelta
from functools import wraps

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from . import clock
from .db import get_db, transaction
from .security import hash_token, new_token, safe_next

bp = Blueprint("auth", __name__)

SESSION_MAX_AGE = timedelta(hours=8)
SESSION_IDLE_LIMIT = timedelta(minutes=60)
LOCKOUT_FAILURES = 5
LOCKOUT_WINDOW = timedelta(minutes=15)
LOCKOUT_DURATION = timedelta(minutes=15)
MIN_PASSWORD_LENGTH = 12

GENERIC_LOGIN_ERROR = "Email or password is incorrect."
LOCKED_MESSAGE = "Too many failed attempts. Try again in 15 minutes."

# A real hash to verify against when the account does not exist, so the response time
# does not reveal whether an email address has an account (NFR-005).
_DUMMY_HASH = None


def normalize_email(email):
    return (email or "").strip().lower()


def hash_password(password):
    method = current_app.config.get("PASSWORD_HASH_METHOD", "scrypt")
    return generate_password_hash(password, method=method)


def password_error(password):
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"The password must be at least {MIN_PASSWORD_LENGTH} characters long."
    return None


# --- Sessions ---------------------------------------------------------------


def start_session(examiner_id):
    token = new_token()
    now = clock.iso()
    get_db().execute(
        "INSERT INTO auth_session (id, examiner_id, created_at, last_active_at) VALUES (?, ?, ?, ?)",
        (hash_token(token), examiner_id, now, now),
    )
    session.clear()  # new session id after login (no fixation)
    session["sid"] = token


def end_session(token_hash):
    get_db().execute(
        "UPDATE auth_session SET ended_at = ? WHERE id = ? AND ended_at IS NULL", (clock.iso(), token_hash)
    )


def end_all_sessions(examiner_id):
    get_db().execute(
        "UPDATE auth_session SET ended_at = ? WHERE examiner_id = ? AND ended_at IS NULL",
        (clock.iso(), examiner_id),
    )


def load_user():
    """before_request: resolve the examiner for this request, or None."""
    g.user = None
    token = session.get("sid")
    if not token:
        return
    db = get_db()
    row = db.execute(
        """SELECT s.id AS sid, s.created_at, s.last_active_at, e.id, e.name, e.email, e.role
             FROM auth_session s JOIN examiner e ON e.id = s.examiner_id
            WHERE s.id = ? AND s.ended_at IS NULL AND e.status = 'active'""",
        (hash_token(token),),
    ).fetchone()
    now = clock.now()
    if (
        row is None
        or now - clock.parse(row["created_at"]) >= SESSION_MAX_AGE
        or now - clock.parse(row["last_active_at"]) >= SESSION_IDLE_LIMIT
    ):
        if row is not None:
            end_session(row["sid"])
        session.pop("sid", None)
        return
    if now - clock.parse(row["last_active_at"]) >= timedelta(seconds=30):
        db.execute("UPDATE auth_session SET last_active_at = ? WHERE id = ?", (clock.iso(now), row["sid"]))
    g.user = {"id": row["id"], "name": row["name"], "email": row["email"], "role": row["role"]}


def current_user():
    return getattr(g, "user", None)


def is_administrator():
    user = current_user()
    return bool(user and user["role"] == "administrator")


def _to_login():
    target = request.full_path.rstrip("?") if request.method == "GET" else None
    return redirect(url_for("auth.login", next=target))


def examiner_required(view):
    """Examiners and administrators (an administrator is an examiner with extra rights)."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            return _to_login()
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            return _to_login()
        if current_user()["role"] != "administrator":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


# --- Login throttling -------------------------------------------------------


def _locked_until(db, email):
    row = db.execute("SELECT locked_until FROM login_throttle WHERE email = ?", (email,)).fetchone()
    if row and row["locked_until"] and clock.parse(row["locked_until"]) > clock.now():
        return row["locked_until"]
    return None


def _record_failure(email):
    with transaction() as db:
        now = clock.now()
        row = db.execute("SELECT * FROM login_throttle WHERE email = ?", (email,)).fetchone()
        if row is None or now - clock.parse(row["window_start"]) >= LOCKOUT_WINDOW:
            failures, window_start = 1, clock.iso(now)
        else:
            failures, window_start = row["failures"] + 1, row["window_start"]
        locked_until = None
        if failures >= LOCKOUT_FAILURES:
            locked_until, failures = clock.iso(now + LOCKOUT_DURATION), 0
        db.execute(
            """INSERT INTO login_throttle (email, failures, window_start, locked_until) VALUES (?, ?, ?, ?)
               ON CONFLICT (email) DO UPDATE SET failures = excluded.failures,
                   window_start = excluded.window_start, locked_until = excluded.locked_until""",
            (email, failures, window_start, locked_until),
        )


def _verify_password(examiner, password):
    global _DUMMY_HASH
    if examiner is None or examiner["status"] != "active":
        if _DUMMY_HASH is None:
            _DUMMY_HASH = hash_password("dummy password for constant-time checks")
        check_password_hash(_DUMMY_HASH, password)
        return False
    return check_password_hash(examiner["password_hash"], password)


# --- Views ------------------------------------------------------------------


@bp.route("/login", methods=["GET", "POST"])
def login():
    next_url = safe_next(request.values.get("next"))
    if current_user() is not None and request.method == "GET":
        return redirect(next_url or url_for("home"))
    if request.method == "GET":
        return render_template("login.html", next_url=next_url, email="")

    email = normalize_email(request.form.get("email"))
    password = request.form.get("password", "")
    db = get_db()

    if _locked_until(db, email):
        # Refuse even a correct password, and do not extend the lock.
        return render_template("login.html", next_url=next_url, email=email, error=LOCKED_MESSAGE), 429

    examiner = db.execute("SELECT * FROM examiner WHERE email = ?", (email,)).fetchone()
    if not _verify_password(examiner, password):
        _record_failure(email)
        return render_template("login.html", next_url=next_url, email=email, error=GENERIC_LOGIN_ERROR), 401

    db.execute("DELETE FROM login_throttle WHERE email = ?", (email,))
    start_session(examiner["id"])
    return redirect(next_url or url_for("home"))


@bp.post("/logout")
def logout():
    token = session.get("sid")
    if token:
        end_session(hash_token(token))
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
