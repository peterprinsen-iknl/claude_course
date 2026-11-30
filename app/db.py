import sqlite3

from flask import current_app, g

from .migrations import MIGRATIONS, NO_FOREIGN_KEYS


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"], isolation_level=None)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA busy_timeout = 5000")
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


class transaction:
    """`with transaction() as db:` runs one atomic unit of work.

    Uses BEGIN IMMEDIATE so concurrent writers queue up instead of both reading stale state.
    """

    def __enter__(self):
        self.db = get_db()
        self.db.execute("BEGIN IMMEDIATE")
        return self.db

    def __exit__(self, exc_type, exc, tb):
        self.db.execute("ROLLBACK" if exc_type else "COMMIT")
        return False


def init_db():
    db = get_db()
    applied = db.execute("PRAGMA user_version").fetchone()[0]
    for number, script in enumerate(MIGRATIONS[applied:], start=applied + 1):
        rebuilds_tables = number in NO_FOREIGN_KEYS
        if rebuilds_tables:
            db.execute("PRAGMA foreign_keys = OFF")  # cannot be changed inside a transaction
        try:
            db.executescript(f"BEGIN;\n{script}\nPRAGMA user_version = {number};\nCOMMIT;")
        finally:
            if rebuilds_tables:
                broken = db.execute("PRAGMA foreign_key_check").fetchall()
                db.execute("PRAGMA foreign_keys = ON")
                if broken:
                    raise RuntimeError(f"Migration {number} left {len(broken)} broken foreign key(s).")


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
