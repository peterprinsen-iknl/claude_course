# 9. Architecture Decisions

Decisions are recorded here, reconstructed from the code, the specs in `docs/specs/` and the git history. There is no separate ADR folder (`docs/architecture/decisions/` or `adr/` does not exist). All dates are 2026-11-30, the day all commits were made. ADR numbers are stable: never renumber, add new ones at the end and supersede old ones by status.

## Decision Log

| ID      | Decision                                                          | Status   | Date       |
| ------- | ----------------------------------------------------------------- | -------- | ---------- |
| ADR-001 | Server-rendered Flask app with minimal JavaScript                 | Accepted | 2026-11-30 |
| ADR-002 | SQLite through stdlib `sqlite3`, no ORM, append-only migrations   | Accepted | 2026-11-30 |
| ADR-003 | Server-side sessions for examiners, with lockout                  | Accepted | 2026-11-30 |
| ADR-004 | Candidates use a personal token link, no account                  | Accepted | 2026-11-30 |
| ADR-005 | Versioned questions                                               | Accepted | 2026-11-30 |
| ADR-006 | Soft delete of questions, no restore                              | Accepted | 2026-11-30 |
| ADR-007 | Question set frozen per attempt at start                          | Accepted | 2026-11-30 |
| ADR-008 | Fixed question weights and fixed 80% pass mark                    | Accepted | 2026-11-30 |
| ADR-009 | Automatic scoring at submit time, totals derived, override on top | Accepted | 2026-11-30 |
| ADR-010 | Default question set shipped in the repository, loaded once       | Accepted | 2026-11-30 |
| ADR-011 | Administrator is an examiner with a role; no password reset       | Accepted | 2026-11-30 |

## ADR-001 Server-rendered Flask app with minimal JavaScript

- Status: Accepted
- Context: Small user base (examiners and candidates of the Nederlandse Gewichthefbond), one deployable, course workspace.
- Decision: Flask 3.1 with Jinja templates (`app/templates/`), blueprints per feature (`questions.py`, `invites.py`, `exam.py`, `results.py`, `accounts.py`, `auth.py`). JavaScript is limited to autosave of answers during the exam.
- Consequences: Simple to run (`flask --app app run`) and test (pytest); no separate frontend build or API contract.

## ADR-002 SQLite through stdlib `sqlite3`, no ORM, append-only migrations

- Status: Accepted
- Context: Low volume, single file to back up, no database server wanted.
- Decision: `app/db.py` uses `sqlite3` with `isolation_level=None` and a `transaction()` helper that issues `BEGIN IMMEDIATE`, so concurrent writers queue instead of reading stale state. Schema lives in `app/migrations.py` as ordered `M1..M8`; the applied count is stored in `PRAGMA user_version`. Existing migrations are not edited; changes are new migrations (for example M7 rebuilds `question` and `mc_option` because SQLite cannot alter a CHECK constraint, run with foreign keys off via `NO_FOREIGN_KEYS`). Constraints (CHECK, UNIQUE, partial unique index `invite_one_active_per_email`) are enforced in the database as well as in code.
- Consequences: Hand-written SQL; table rebuilds needed for some changes; writes are serialized (acceptable at this scale). Moving to another database engine is not planned or prepared.

## ADR-003 Server-side sessions for examiners, with lockout

- Status: Accepted
- Context: Examiner pages expose candidate data and must be revocable immediately (spec 007).
- Decision: Login stores a session row in `auth_session`; the browser cookie holds only a random token (`session["sid"]`), the table stores its SHA-256 (`security.hash_token`). Sessions end after 8 hours or 60 minutes idle (`SESSION_MAX_AGE`, `SESSION_IDLE_LIMIT`); a new session is started at login (no fixation); sessions can be ended server-side (`end_all_sessions`). After 5 failed logins within 15 minutes the account is locked for 15 minutes (`login_throttle`). Passwords use werkzeug `scrypt` hashes. Cookies: HttpOnly, SameSite=Lax, Secure when `SESSION_COOKIE_SECURE=1`.
- Consequences: One database read per request; removing an examiner takes effect at once. Lifetimes are constants in `app/auth.py`, not configuration.

## ADR-004 Candidates use a personal token link, no account

- Status: Accepted
- Context: Candidates take the exam once, remotely; accounts would be overhead (spec 004, 005).
- Decision: Each `invite` has a random `token` (`secrets.token_urlsafe(32)`), part of the link `/exam/<token>`, mailed to the candidate. The token is stored readable (not hashed) so a resend sends the same link. One attempt per invite (`exam_attempt.invite_id` UNIQUE); an email has at most one active invite; an invite can be revoked.
- Consequences: Anyone with the link can take the exam; forwarding the link is not prevented (accepted risk, spec 004 EC-6). Database leakage exposes valid links of unfinished invites.

## ADR-005 Versioned questions

- Status: Accepted
- Context: Questions get edited (spec 003) while attempts exist; results must stay explainable.
- Decision: `question` holds identity and `current_version`; content lives in `question_version`, `mc_option` and `series_entry` per version (M3). An edit creates a new version. Attempts reference `(question_id, question_version)`.
- Consequences: Old attempts are scored and reviewed against the version the candidate saw (`scoring.score_attempt` uses `qbank.load_version`); storage grows with edits.

## ADR-006 Soft delete of questions, no restore

- Status: Accepted
- Context: Deleting must not break existing attempts and results.
- Decision: Deleting sets `question.deleted_at`; the exam start selects only `deleted_at IS NULL`. Restoring is not offered (spec 003 open question 1, confirmed 2026-11-30).
- Consequences: Deleted rows stay in the database; no hard-delete path exists in the app.

## ADR-007 Question set frozen per attempt at start

- Status: Accepted
- Context: A candidate must see a stable exam, also when the bank changes during it.
- Decision: At start `exam.py` writes `attempt_question` rows with version, position and `option_order` (M5) for all non-deleted questions.
- Consequences: Later edits or deletes do not affect a running attempt.

## ADR-008 Fixed question weights and fixed 80% pass mark

- Status: Accepted
- Context: Product owner decisions (specs 002, 006, confirmed 2026-11-30).
- Decision: Multiple-choice and true/false are worth 1 point, open number-series questions 4 points (minus 1 per error, minimum 0; an unanswered open question is 4 minus the number of correct entries). `PASS_PERCENT = 80` in `app/scoring.py`, "deliberately not configurable"; passed means `total * 100 >= 80 * max_total`.
- Consequences: Changing the mark or weights requires a code change and deploy. Existing scores store `max_score` per question (M6), so past scores keep their weight.

## ADR-009 Automatic scoring at submit time, totals derived, override on top

- Status: Accepted
- Context: Results should be reproducible and correctable (spec 006).
- Decision: `scoring.score_attempt` runs once at submit and writes `question_score.automatic_score` and an `attempt_result` row. Totals are derived, never stored. Examiners can add an `override_score` with a mandatory note, guarded by optimistic locking (`revision`); a result is visible to the candidate only after release (`attempt_result.released_at`). Free-text manual grading is out of scope.
- Consequences: A change to scoring rules does not rescore old attempts automatically.

## ADR-010 Default question set shipped in the repository, loaded once

- Status: Accepted
- Context: Examiners should start with the IWF 2026 questions (commits 8a6fc56, 5e24dd7).
- Decision: `app/data/default_questions.json` (101 questions) is loaded by `seed.py` on first start of a new database, remembered in `app_setting` key `default_questions_loaded` (M8), so later edits or deletes are not undone. `SEED_DEFAULT_QUESTIONS=0` disables it. `flask import-questions` (pypdf) and `export-default-questions` maintain the set; the importer skips questions already present.
- Consequences: The question content is in git; a new database starts non-empty by default.

## ADR-011 Administrator is an examiner with a role; no password reset

- Status: Accepted
- Context: Spec 007, confirmed 2026-11-30.
- Decision: One `examiner` table with `role` in (`examiner`, `administrator`) and `status` in (`invited`, `active`, `removed`). The first administrator is created with `flask create-admin`; others are added through set-password links (`set_password_link`). No password reset and no promotion to administrator; remove and re-add instead.
- Consequences: A forgotten password costs an administrator action; the first administrator can only be fixed via the CLI.
