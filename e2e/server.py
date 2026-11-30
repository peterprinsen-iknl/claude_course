"""Starts the app on a throwaway database for the Playwright E2E tests.

Usage: python e2e/server.py <port>
The database lives in a temp folder and is removed on exit. CSRF stays enabled.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["SEED_DEFAULT_QUESTIONS"] = "0"

from app import clock, create_app  # noqa: E402
from app.auth import hash_password  # noqa: E402
from app.db import get_db  # noqa: E402

ADMIN_EMAIL = "admin@e2e.test"
ADMIN_PASSWORD = "e2e-password-123"


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5055
    with tempfile.TemporaryDirectory() as folder:
        app = create_app(
            {
                "SECRET_KEY": "e2e",
                "DATABASE": os.path.join(folder, "e2e.sqlite"),
                "PASSWORD_HASH_METHOD": "pbkdf2:sha256:1000",
                "BASE_URL": f"http://127.0.0.1:{port}",
            }
        )
        with app.app_context():
            get_db().execute(
                """INSERT INTO examiner (id, name, email, role, status, password_hash, created_at)
                   VALUES (?, ?, ?, 'administrator', 'active', ?, ?)""",
                (str(uuid.uuid4()), "E2E Admin", ADMIN_EMAIL, hash_password(ADMIN_PASSWORD), clock.iso()),
            )
        app.run(host="127.0.0.1", port=port, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
