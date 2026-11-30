"""Ordered schema migrations. The database's PRAGMA user_version is the number applied.

Never edit a migration that has been committed; append a new one.
"""

# 1: spec 001 - questions with three options
M1 = """
CREATE TABLE question (
    id         TEXT PRIMARY KEY,
    type       TEXT NOT NULL CHECK (type IN ('multiple-choice')),
    text       TEXT NOT NULL CHECK (length(trim(text)) > 0 AND length(text) <= 500),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    created_by TEXT NOT NULL
);

CREATE TABLE answer_option (
    id          TEXT PRIMARY KEY,
    question_id TEXT NOT NULL REFERENCES question (id) ON DELETE CASCADE,
    text        TEXT NOT NULL CHECK (length(trim(text)) > 0 AND length(text) <= 200),
    is_correct  INTEGER NOT NULL CHECK (is_correct IN (0, 1)),
    position    INTEGER NOT NULL CHECK (position BETWEEN 1 AND 3),
    UNIQUE (question_id, position),
    UNIQUE (question_id, text)
);
"""

# 2: spec 007 - examiner accounts, sessions, login throttling
M2 = """
CREATE TABLE examiner (
    id            TEXT PRIMARY KEY,
    name          TEXT NOT NULL CHECK (length(trim(name)) > 0 AND length(name) <= 200),
    email         TEXT NOT NULL UNIQUE CHECK (length(email) <= 254),
    role          TEXT NOT NULL CHECK (role IN ('examiner', 'administrator')),
    status        TEXT NOT NULL CHECK (status IN ('invited', 'active', 'removed')),
    password_hash TEXT,
    created_at    TEXT NOT NULL,
    removed_at    TEXT,
    CHECK (status <> 'active' OR password_hash IS NOT NULL)
);

CREATE TABLE set_password_link (
    id          TEXT PRIMARY KEY,
    examiner_id TEXT NOT NULL REFERENCES examiner (id),
    token_hash  TEXT NOT NULL UNIQUE,
    created_at  TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    used_at     TEXT
);

CREATE TABLE auth_session (
    id             TEXT PRIMARY KEY,
    examiner_id    TEXT NOT NULL REFERENCES examiner (id),
    created_at     TEXT NOT NULL,
    last_active_at TEXT NOT NULL,
    ended_at       TEXT
);

-- Keyed by email, not by account, so unknown addresses are throttled exactly like known ones.
CREATE TABLE login_throttle (
    email        TEXT PRIMARY KEY,
    failures     INTEGER NOT NULL,
    window_start TEXT NOT NULL,
    locked_until TEXT
);
"""

MIGRATIONS = [M1, M2]
