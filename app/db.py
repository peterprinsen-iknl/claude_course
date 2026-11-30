import sqlite3

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS question (
    id         TEXT PRIMARY KEY,
    type       TEXT NOT NULL CHECK (type IN ('multiple-choice')),
    text       TEXT NOT NULL CHECK (length(trim(text)) > 0 AND length(text) <= 500),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    created_by TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS answer_option (
    id          TEXT PRIMARY KEY,
    question_id TEXT NOT NULL REFERENCES question (id) ON DELETE CASCADE,
    text        TEXT NOT NULL CHECK (length(trim(text)) > 0 AND length(text) <= 200),
    is_correct  INTEGER NOT NULL CHECK (is_correct IN (0, 1)),
    position    INTEGER NOT NULL CHECK (position BETWEEN 1 AND 3),
    UNIQUE (question_id, position),
    UNIQUE (question_id, text)
);
"""


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    get_db().executescript(SCHEMA)


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
