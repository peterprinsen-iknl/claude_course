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

# 3: spec 002 + 003 - open number-series questions and versioned questions
M3 = """
-- Questions created with the placeholder login (before spec 007) have no examiner row.
INSERT INTO examiner (id, name, email, role, status, created_at, removed_at)
SELECT DISTINCT created_by, 'Placeholder examiner', 'placeholder-' || created_by || '@invalid',
       'examiner', 'removed', strftime('%Y-%m-%dT%H:%M:%SZ', 'now'), strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
  FROM question WHERE created_by NOT IN (SELECT id FROM examiner);

ALTER TABLE question RENAME TO question_old;
ALTER TABLE answer_option RENAME TO answer_option_old;

CREATE TABLE question (
    id              TEXT PRIMARY KEY,
    type            TEXT NOT NULL CHECK (type IN ('multiple-choice', 'open-number-series')),
    current_version INTEGER NOT NULL CHECK (current_version >= 1),
    created_at      TEXT NOT NULL,
    created_by      TEXT NOT NULL REFERENCES examiner (id),
    deleted_at      TEXT
);

-- An immutable snapshot of a question; answers refer to a specific version.
CREATE TABLE question_version (
    question_id TEXT NOT NULL REFERENCES question (id),
    version     INTEGER NOT NULL CHECK (version >= 1),
    text        TEXT NOT NULL CHECK (length(trim(text)) > 0 AND length(text) <= 500),
    created_at  TEXT NOT NULL,
    created_by  TEXT NOT NULL REFERENCES examiner (id),
    PRIMARY KEY (question_id, version)
);

CREATE TABLE mc_option (
    id          TEXT PRIMARY KEY,
    question_id TEXT NOT NULL,
    version     INTEGER NOT NULL,
    text        TEXT NOT NULL CHECK (length(trim(text)) > 0 AND length(text) <= 200),
    is_correct  INTEGER NOT NULL CHECK (is_correct IN (0, 1)),
    position    INTEGER NOT NULL CHECK (position BETWEEN 1 AND 3),
    FOREIGN KEY (question_id, version) REFERENCES question_version (question_id, version),
    UNIQUE (question_id, version, position),
    UNIQUE (question_id, version, text)
);

CREATE TABLE series_entry (
    id          TEXT PRIMARY KEY,
    question_id TEXT NOT NULL,
    version     INTEGER NOT NULL,
    number      INTEGER NOT NULL CHECK (number BETWEEN 0 AND 999999),
    has_plus    INTEGER NOT NULL CHECK (has_plus IN (0, 1)),
    position    INTEGER NOT NULL CHECK (position BETWEEN 1 AND 10),
    FOREIGN KEY (question_id, version) REFERENCES question_version (question_id, version),
    UNIQUE (question_id, version, number, has_plus),
    UNIQUE (question_id, version, position)
);

INSERT INTO question (id, type, current_version, created_at, created_by)
SELECT id, 'multiple-choice', 1, created_at, created_by FROM question_old;
INSERT INTO question_version (question_id, version, text, created_at, created_by)
SELECT id, 1, text, created_at, created_by FROM question_old;
INSERT INTO mc_option (id, question_id, version, text, is_correct, position)
SELECT id, question_id, 1, text, is_correct, position FROM answer_option_old;

DROP TABLE answer_option_old;
DROP TABLE question_old;
"""

# 4: spec 004 - invites
M4 = """
CREATE TABLE invite (
    id              TEXT PRIMARY KEY,
    candidate_name  TEXT NOT NULL CHECK (length(trim(candidate_name)) > 0 AND length(candidate_name) <= 200),
    candidate_email TEXT NOT NULL CHECK (length(candidate_email) <= 254),
    token           TEXT NOT NULL UNIQUE,  -- part of the exam link; kept readable so the same link can be resent
    status          TEXT NOT NULL CHECK (status IN ('invited', 'started', 'submitted', 'revoked')),
    created_by      TEXT NOT NULL REFERENCES examiner (id),
    created_at      TEXT NOT NULL,
    started_at      TEXT,
    submitted_at    TEXT,
    revoked_at      TEXT
);

-- An email address has at most one invite that is still active.
CREATE UNIQUE INDEX invite_one_active_per_email ON invite (candidate_email) WHERE status IN ('invited', 'started');
"""

# 5: spec 005 - taking the exam
M5 = """
CREATE TABLE exam_attempt (
    id           TEXT PRIMARY KEY,
    invite_id    TEXT NOT NULL UNIQUE REFERENCES invite (id),  -- one attempt per invite
    started_at   TEXT NOT NULL,
    submitted_at TEXT
);

-- A question as presented to this candidate: version, order and option order are fixed at the start.
CREATE TABLE attempt_question (
    id               TEXT PRIMARY KEY,
    attempt_id       TEXT NOT NULL REFERENCES exam_attempt (id),
    question_id      TEXT NOT NULL,
    question_version INTEGER NOT NULL,
    position         INTEGER NOT NULL CHECK (position >= 1),
    option_order     TEXT,  -- JSON list of option ids (multiple-choice only)
    FOREIGN KEY (question_id, question_version) REFERENCES question_version (question_id, version),
    UNIQUE (attempt_id, position),
    UNIQUE (attempt_id, question_id)
);

-- No row means the question is unanswered.
CREATE TABLE answer (
    id                 TEXT PRIMARY KEY,
    attempt_question_id TEXT NOT NULL UNIQUE REFERENCES attempt_question (id),
    selected_option_id TEXT REFERENCES mc_option (id),
    entries            TEXT,  -- JSON [[number, hasPlus], ...] (open questions only)
    updated_at         TEXT NOT NULL,
    CHECK ((selected_option_id IS NULL) <> (entries IS NULL))
);
"""

# 6: spec 006 - scores and results
M6 = """
-- One row per submitted attempt. Totals are derived from question_score, never stored.
CREATE TABLE attempt_result (
    attempt_id  TEXT PRIMARY KEY REFERENCES exam_attempt (id),
    released_at TEXT,
    released_by TEXT REFERENCES examiner (id)
);

CREATE TABLE question_score (
    id                  TEXT PRIMARY KEY,
    attempt_question_id TEXT NOT NULL UNIQUE REFERENCES attempt_question (id),
    max_score           INTEGER NOT NULL CHECK (max_score >= 1),
    automatic_score     INTEGER NOT NULL CHECK (automatic_score >= 0 AND automatic_score <= max_score),
    override_score      INTEGER CHECK (override_score IS NULL OR (override_score >= 0 AND override_score <= max_score)),
    override_note       TEXT CHECK (override_note IS NULL OR (length(trim(override_note)) > 0 AND length(override_note) <= 1000)),
    overridden_by       TEXT REFERENCES examiner (id),
    overridden_at       TEXT,
    revision            INTEGER NOT NULL DEFAULT 0,  -- optimistic locking for concurrent overrides
    CHECK ((override_score IS NULL) = (override_note IS NULL))
);
"""

# 7: spec 008 + spec 001 change - true/false questions, answer options up to 400 characters.
# SQLite cannot change a CHECK constraint, so both tables are rebuilt (the documented procedure:
# create new, copy, drop old, rename). Runs with foreign keys off, see NO_FOREIGN_KEYS.
M7 = """
CREATE TABLE question_new (
    id              TEXT PRIMARY KEY,
    type            TEXT NOT NULL CHECK (type IN ('multiple-choice', 'true-false', 'open-number-series')),
    current_version INTEGER NOT NULL CHECK (current_version >= 1),
    created_at      TEXT NOT NULL,
    created_by      TEXT NOT NULL REFERENCES examiner (id),
    deleted_at      TEXT
);
INSERT INTO question_new (id, type, current_version, created_at, created_by, deleted_at)
SELECT id, type, current_version, created_at, created_by, deleted_at FROM question;
DROP TABLE question;
ALTER TABLE question_new RENAME TO question;

CREATE TABLE mc_option_new (
    id          TEXT PRIMARY KEY,
    question_id TEXT NOT NULL,
    version     INTEGER NOT NULL,
    text        TEXT NOT NULL CHECK (length(trim(text)) > 0 AND length(text) <= 400),
    is_correct  INTEGER NOT NULL CHECK (is_correct IN (0, 1)),
    position    INTEGER NOT NULL CHECK (position BETWEEN 1 AND 3),
    FOREIGN KEY (question_id, version) REFERENCES question_version (question_id, version),
    UNIQUE (question_id, version, position),
    UNIQUE (question_id, version, text)
);
INSERT INTO mc_option_new (id, question_id, version, text, is_correct, position)
SELECT id, question_id, version, text, is_correct, position FROM mc_option;
DROP TABLE mc_option;
ALTER TABLE mc_option_new RENAME TO mc_option;
"""

# 8: remember one-off set-up work (for example that the default questions were loaded)
M8 = """
CREATE TABLE app_setting (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

NO_FOREIGN_KEYS = {7}  # migration numbers that must run with PRAGMA foreign_keys = OFF

MIGRATIONS = [M1, M2, M3, M4, M5, M6, M7, M8]
