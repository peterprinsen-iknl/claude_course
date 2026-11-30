# 8. Cross-cutting Concepts

## Domain Model

Tables are created by `app/migrations.py`. Each question has an identity (`question`) and immutable versions (`question_version`, with `mc_option` or `series_entry` rows). An `invite` gives a candidate access through a token. Starting it creates an `exam_attempt` with `attempt_question` rows, each pinned to a question version. The candidate's `answer` rows point at those rows. Scoring at submit writes `question_score` (per question) and `attempt_result` (per attempt).

```mermaid
erDiagram
    question ||--|{ question_version : "has versions"
    question_version ||--o{ mc_option : contains
    question_version ||--o{ series_entry : contains
    invite ||--o| exam_attempt : starts
    exam_attempt ||--|{ attempt_question : asks
    attempt_question ||--o| answer : "answered by"
    attempt_question ||--o| question_score : "scored as"
    exam_attempt ||--o| attempt_result : "results in"
```

Question kinds (`app/qbank.py`): `multiple-choice` (3 options), `true-false` (stored as two `mc_option` rows, "True" first) and `open-number-series`. Multiple-choice and true/false are worth 1 point (`MULTIPLE_CHOICE_POINTS`); open questions use `OPEN_QUESTION_POINTS` from `app/series.py`. Roles: `examiner` and `administrator` (an administrator is an examiner with extra rights). Candidates have no account.

## Security

| Concept | Implementation |
|---|---|
| Password hashing | `werkzeug.security` with method from `PASSWORD_HASH_METHOD` (default `scrypt`); minimum length 12 (`MIN_PASSWORD_LENGTH` in `app/auth.py`). |
| Server-side sessions | The Flask cookie holds only a random token (`session["sid"]`); `auth_session` stores its SHA-256 hash (`security.hash_token`). The session is cleared at login (no fixation). Limits: 8 hours absolute (`SESSION_MAX_AGE`), 60 minutes idle (`SESSION_IDLE_LIMIT`). Logout and deactivated examiners end sessions (`end_session`, `end_all_sessions`). |
| Cookie flags | `SESSION_COOKIE_HTTPONLY=True`, `SESSION_COOKIE_SAMESITE="Lax"`, `SESSION_COOKIE_SECURE` only when env `SESSION_COOKIE_SECURE=1`. With the secure flag the app also sends `Strict-Transport-Security: max-age=31536000`. HTTPS itself is not terminated by the app. |
| Tokens | `security.new_token()` gives 256 bits (`secrets.token_urlsafe(32)`). Session and set-password tokens are stored hashed. Candidate invite tokens are stored unhashed in `invite.token`, so the same link can be sent again (`invites.invite_resend`). They are shown to logged-in examiners in the invite list (`invites.invite_list`). |
| CSRF | `security.check_csrf` runs as `before_request` for all non-GET/HEAD/OPTIONS requests; token in session, sent as form field `csrf_token` or header `X-CSRF-Token`, compared with `secrets.compare_digest`. Failure returns 400. Switchable with `CSRF_ENABLED` (off only in tests). |
| Lockout | 5 failed logins within 15 minutes lock the email for 15 minutes (`login_throttle`, `LOCKOUT_*`). A locked account refuses even the correct password (HTTP 429). |
| No user enumeration | One generic login error; a dummy hash is verified for unknown or inactive accounts so timing does not reveal them. |
| Access control | `auth.examiner_required` (redirect to login) and `auth.admin_required` (403). Candidate routes under `/exam/<token>` need only the token. |
| Safe redirects | `security.safe_next` accepts only relative paths for `next`. |
| Caching | `Cache-Control: no-store` on every response for a logged-in examiner (`app/__init__.py`) and on the results export (`app/results.py`). |
| Absolute URLs | `security.external_url` uses `BASE_URL` when set, so the Host header is not trusted in emails. |

## Persistence

- SQLite through stdlib `sqlite3`, no ORM. File from config `DATABASE` (default `instance/exam.sqlite`).
- `db.get_db()` opens one connection per request (`flask.g`), `isolation_level=None` (autocommit), `row_factory=sqlite3.Row`, `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 5000`; closed on app-context teardown.
- `db.transaction()` is a context manager: `BEGIN IMMEDIATE`, then `COMMIT` or `ROLLBACK` on exception. Writers queue instead of reading stale state. Used for multi-statement writes such as `qbank.create_question`, the exam submit (submit and scoring in one transaction) and login failure counting.
- Migrations: `app/migrations.py` holds an append-only list `MIGRATIONS` (M1..M8). `db.init_db()` runs at app start, reads `PRAGMA user_version`, and applies the missing ones, each inside `BEGIN ... PRAGMA user_version = n; COMMIT`. Migration numbers in `NO_FOREIGN_KEYS` (only 7, a table rebuild) run with foreign keys off, followed by `PRAGMA foreign_key_check`.
- Timestamps are stored as UTC text (see Time handling).

### Question versioning and soft delete

- An edit never changes a version: `qbank.update_question` inserts version n+1 and moves `question.current_version`. An edit that changes nothing returns "unchanged" and creates no version.
- `attempt_question` pins the version asked, so answers and results keep their original text.
- Edit conflicts: if `current_version` differs from the version the form was opened on, `qbank.VersionConflict` is raised.
- Delete is soft: `question.deleted_at` is set. Lists, new exams and imports filter on `deleted_at IS NULL`; versions stay for existing answers. Deleting twice is treated as success.
- Scores use optimistic locking: `question_score.revision` must match when an examiner overrides a score (`app/results.py`).

### Double-submit protection

`security.issue_form_token` / `consume_form_token` store a one-time token per form in the session. The first POST with it performs the action; a second one is refused ("This form was already submitted." in `app/invites.py`). Used for adding and editing questions (`app/questions.py`), new invites and new examiners. Submitting an exam twice is also harmless: the attempt is already submitted and nothing more happens (`app/exam.py`).

## Time handling

`app/clock.py` is the only time source: `now()` (UTC), `iso()` and `parse()` with format `%Y-%m-%dT%H:%M:%SZ`. Modules call `clock.now()` / `clock.iso()` instead of `datetime.now()`. Tests move time by patching `app.clock.now` (`FakeClock` in `tests/conftest.py`).

## Logging and Monitoring

Only Flask's `app.logger` is used: development mail output (`app/mail.py`), mail failures, and the count of loaded default questions (`app/seed.py`). No structured logging, metrics or monitoring is implemented.

## Error Handling

- `app/__init__.py` registers handlers for 400, 403 and 404 that render `templates/error.html` with a plain message. There is no handler for 500 or other codes (Flask defaults apply).
- Validation errors are returned as `{field: message}` by `qbank.validate_*` and shown next to the form fields; the form keeps the input.
- Domain exceptions: `qbank.VersionConflict`, `mail.MailError`. A `MailError` is caught by the views in `app/invites.py` and `app/accounts.py`.
- Failed login gives 401 (generic message) or 429 (locked); CSRF failure gives 400.
- There is no custom exception hierarchy.

## Email

`mail.send_mail(to, subject, body)` sends plain-text mail over SMTP (`smtplib`, optional STARTTLS and login, timeout 10 s). Without `MAIL_SERVER` nothing is sent: the message is logged and appended to `app.extensions["outbox"]`, which the tests read. `config["MAIL_FAIL"]` lets tests simulate an outage. SMTP errors raise `MailError`. Used for candidate invites and examiner set-password links. Links are built with `security.external_url`.

## Configuration

Set in `create_app()` (`app/__init__.py`) from environment variables; `create_app(test_config)` overrides them.

| Key | Env variable | Default |
|---|---|---|
| `SECRET_KEY` | `SECRET_KEY` | random key written to `instance/secret_key` |
| `DATABASE` | none | `instance/exam.sqlite` |
| `BASE_URL` | `BASE_URL` | none (uses request host) |
| `CSRF_ENABLED` | none | `True` |
| `SEED_DEFAULT_QUESTIONS` | `SEED_DEFAULT_QUESTIONS` | on; `0` disables |
| `SESSION_COOKIE_SECURE` | `SESSION_COOKIE_SECURE` | off; `1` enables |
| `MAIL_SERVER`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM` | same names | none; `MAIL_FROM` `exam@localhost` |
| `MAIL_PORT` | `MAIL_PORT` | 25 |
| `MAIL_USE_TLS` | `MAIL_USE_TLS` | off; `1` enables |
| `PASSWORD_HASH_METHOD` | none | `scrypt` (when absent) |

Policy values (session limits, lockout, `PASS_PERCENT = 80` in `app/scoring.py`) are constants in code, not configuration.

## Data import

- `flask import-questions --questions Q.pdf --answers A.pdf [--examiner EMAIL] [--dry-run]` reads the IWF exam PDFs with `pypdf` (`app/importer.py`). `apply_plan` skips questions already present, so repeats create no duplicates. Without `--examiner` a "Question import" service account is credited.
- `flask export-default-questions` writes the parsed plan to `app/data/default_questions.json` (101 questions).
- On a new database `seed.seed_default_questions` loads that file once at startup; the flag `default_questions_loaded` in `app_setting` (migration M8) prevents reloading after examiners edit or delete questions.
- `flask create-admin` creates the first administrator.

## Testing

- pytest, tests in `tests/`, one file per spec plus `tests/test_default_questions.py` and `tests/test_import_questions.py`; Flask test client against the real SQLite code, no mocks of the database.
- `tests/conftest.py`: each test gets a fresh database in `tmp_path`; `CSRF_ENABLED=False`; fast hashing (`pbkdf2:sha256:1000`); `BASE_URL=http://exam.test`; `SEED_DEFAULT_QUESTIONS=0`; fixtures `examiner_client`, `admin_client`, `fake_clock`, `outbox`, `query`, `add_mc`, `add_open`, `make_invite`.
- No end-to-end browser tests and no coverage tooling are configured. Because CSRF is off in tests, `check_csrf` itself is not exercised through the shared fixtures (not verified whether any test enables it).

## Language

All UI text, messages, code and documentation are in English (templates in `app/templates/`, message constants in `app/auth.py`). There is no translation mechanism.

## Build and Deployment

No build step, CI/CD pipeline or deployment automation exists in the repository (`.github/` contains agents and skills only, no workflows). Run with `venv/Scripts/python -m flask --app app run` and test with `venv/Scripts/python -m pytest -q`. Production requirements named in code: HTTPS with `SESSION_COOKIE_SECURE=1` (NFR-003), SMTP settings and `BASE_URL`. The choice of production web server is undecided.
