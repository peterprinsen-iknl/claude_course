"""Tokens, CSRF protection and one-time form tokens."""

import hashlib
import secrets
from urllib.parse import urlparse

from flask import abort, current_app, request, session, url_for


def new_token():
    """256 bits of randomness, URL safe."""
    return secrets.token_urlsafe(32)


def hash_token(token):
    """Tokens that only need to be verified (sessions, set-password links) are stored hashed."""
    return hashlib.sha256(token.encode()).hexdigest()


def external_url(endpoint, **values):
    """Absolute URL for use in emails. Uses BASE_URL when configured so the Host header is not trusted."""
    base = current_app.config.get("BASE_URL")
    if base:
        return base.rstrip("/") + url_for(endpoint, **values)
    return url_for(endpoint, _external=True, **values)


# --- CSRF -------------------------------------------------------------------


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def check_csrf():
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
    expected = session.get("csrf", "")
    if not expected or not secrets.compare_digest(sent, expected):
        abort(400, "Your form has expired. Go back, reload the page and try again.")


# --- One-time form tokens (a double submit performs the action once) --------


def issue_form_token(name):
    token = secrets.token_hex(16)
    session[f"form_token_{name}"] = token
    return token


def peek_form_token(name):
    return session.get(f"form_token_{name}")


def consume_form_token(name, sent):
    """True exactly once per issued token."""
    expected = session.get(f"form_token_{name}")
    if not expected or not secrets.compare_digest(sent or "", expected):
        return False
    session.pop(f"form_token_{name}", None)
    return True


# --- Redirects --------------------------------------------------------------


def safe_next(target):
    """Only allow relative redirects within this site."""
    if not target:
        return None
    parts = urlparse(target)
    if parts.scheme or parts.netloc or not target.startswith("/") or target.startswith("//"):
        return None
    return target
