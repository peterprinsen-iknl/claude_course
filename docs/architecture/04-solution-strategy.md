# 4. Solution Strategy

The system is one Flask application with server-rendered pages, one SQLite file and no external services except optional SMTP. Examiners (and administrators, who are examiners with extra rights) work behind a login; candidates have no account and use a personal, unguessable invite link under `/exam/<token>`. Specs in `docs/specs/` drive the design and the tests.

## Technology Decisions

| Decision | Rationale (as far as traceable) |
| -------- | ------------------------------- |
| Python 3.15 in `venv/`, Flask 3.1 (`requirements.txt`: `Flask>=3.1`, `pytest>=9.0`, `pypdf>=5.0`) | Course environment is Python (`CLAUDE.md`); Flask keeps routing, sessions and Jinja in one small dependency set. |
| Server-rendered Jinja templates in `app/templates/`, plain JavaScript only for answer autosave (`fetch` in `exam_question.html`) | Small team and few pages; a viewport meta tag in `base.html` serves phone use (spec 005 NFR-005). Correct answers stay on the server (spec 005 NFR-004). |
| SQLite via stdlib `sqlite3`, no ORM (`app/db.py`); file `instance/exam.sqlite` (config `DATABASE`) | No database server to run; the load (spec 005 NFR-006: 50 simultaneous candidates) fits a single file. `PRAGMA foreign_keys = ON`, `busy_timeout = 5000`. |
| `transaction()` uses `BEGIN IMMEDIATE` | Concurrent writers queue instead of reading stale state; edits, submit and scoring are all-or-nothing (spec 003 NFR-003). |
| Append-only migrations `M1`..`M8` in `app/migrations.py`, applied at start-up and tracked by `PRAGMA user_version` | No migration tool; schema is reproducible from an empty file. M7 runs with foreign keys off (`NO_FOREIGN_KEYS`) because it rebuilds tables. |
| Versioned questions (`question`, `question_version`, `mc_option`, `series_entry`; `app/qbank.py`) | An attempt keeps the version of a question it was given (`attempt_question.question_version`), so later edits do not change past results. |
| Server-side sessions (`auth_session`), tokens stored as SHA-256 hashes (`app/security.py`), passwords hashed with werkzeug `scrypt` (`app/auth.py`) | Spec 007 NFR-001/002/004: slow salted hashes, 256-bit tokens, immediate revocation by deleting a row. |
| Own CSRF check (`security.check_csrf`, `X-CSRF-Token` header for autosave) and one-time form tokens | No extension needed; a double submit performs an action once. |
| `mail.py` sends via SMTP (`MAIL_SERVER` etc.) or, if unset, only logs and keeps mails in `app.extensions["outbox"]` | Works without a mail server in development and tests. |
| `pypdf` importer (`app/importer.py`) and shipped `app/data/default_questions.json` (101 IWF 2026 questions) | Default bank on a new database, loaded once (`seed.py`, `app_setting`); `SEED_DEFAULT_QUESTIONS=0` disables it. |
| `clock.py` as single time source | Tests move time (`monkeypatch` of `app.clock.now`) for session, lockout and revoke scenarios. |
| `PASS_PERCENT = 80` as a constant in `app/scoring.py` | Deliberately not configurable (comment in code). |

No deployment tooling, WSGI server choice or CI is decided in the repository (`.github/` holds only `agents/` and `skills/`, no workflows).

## Top-level Decomposition

`app/` is a flat package: one module per concern, one Flask blueprint per user-facing area, registered in `create_app` (`app/__init__.py`).

```mermaid
flowchart TD
    init["__init__: create_app"] --> bp
    subgraph bp [Blueprints / pages]
        auth
        accounts
        questions
        invites
        exam
        results
    end
    questions --> qbank
    qbank --> series
    exam --> scoring
    results --> scoring
    scoring --> series
    invites --> mail
    accounts --> mail
    bp --> db
    auth --> security
    bp --> clock
```

| Layer | Modules |
| ----- | ------- |
| Wiring and infrastructure | `__init__.py` (config, hooks, error handlers 400/403/404), `db.py`, `migrations.py`, `clock.py`, `mail.py`, `security.py` |
| Examiner access | `auth.py` (login, sessions, lockout, decorators), `accounts.py` (administrator manages examiners, set-password links) |
| Question bank | `qbank.py` (validation and versioned storage), `series.py` (number-series parsing and scoring), `questions.py` (add/edit/delete pages) |
| Candidates and results | `invites.py`, `exam.py` (candidate flow), `scoring.py` (scores at submit), `results.py` (overview, CSV, review, override, release) |
| Content and operations | `importer.py`, `seed.py`, `cli.py` (`create-admin`, `import-questions`, `export-default-questions`), `data/` |

## Approaches to Achieve Quality Goals

Derived from the NFRs in the specs (section 1 is written separately; align names there).

| Quality Goal | Approach |
| ------------ | -------- |
| Security: access control | `@auth.examiner_required` and administrator decorators on examiner pages; `auth.load_user` runs before every request, so a revoked or removed account loses access on its next request (specs 004 NFR-003, 007 NFR-004). Candidates only reach their own attempt via the token (`exam.find_invite`, spec 005 NFR-003). |
| Security: credentials and tokens | `scrypt` password hashes; `new_token()` gives 256 bits; sessions and set-password links stored hashed; lockout after 5 failures in 15 minutes (`LOCKOUT_*` in `auth.py`); sessions expire after 8 h or 60 min idle. |
| Security: web hardening | CSRF on all non-GET requests; Jinja autoescaping (spec 001 NFR-003); `safe_next` for redirects; cookies `HttpOnly`, `SameSite=Lax`, `Secure` with `SESSION_COOKIE_SECURE=1`; HSTS then; `BASE_URL` avoids trusting the Host header in mails; `Cache-Control: no-store` on examiner pages. |
| Exam integrity | Correct answers are only used server-side; scores are computed once at submit (`scoring.score_attempt`); overrides are recorded separately (spec 006 NFR-006). |
| Reliability: no lost answers | Autosave per answer through `exam.save_answer`; each save is one transaction; the client retries the last unsaved change (spec 005 NFR-002). Whether the retry logic fully meets the NFR is not verified here. |
| Data integrity | Foreign keys on, `BEGIN IMMEDIATE` transactions, versioned questions, append-only migrations. |
| Performance and scalability | Single SQLite file with short transactions, no heavy computation (scoring runs per attempt at submit). Targets (p95 under 1-2 s, 50 concurrent candidates, 500 candidates in the overview) come from the specs; no load test exists in `tests/`. |
| Usability | Responsive viewport, plain HTML forms that work without client logic except autosave. |
| Privacy | Candidate data shown only to examiners; CSV export generated on request, not stored (spec 006 NFR-005). |
| Testability | Time source in `clock.py`, in-memory outbox, `CSRF_ENABLED` and `PASSWORD_HASH_METHOD` overridable via `create_app(test_config)`; `tests/conftest.py` fixtures. |

## Organizational Decisions

- **Spec-driven development**: stories in `docs/product/story-map.md` (made with the `story-mapping` skill), then one spec per story or group of stories in `docs/specs/001..008` (made with the `spec` skill in `.claude/skills/`; a counterpart sits in `.github/skills/`), each with requirements, scenarios and NFRs.
- **One implementation commit per spec**: git log shows "Implement spec NNN: ..." for specs 001-007 in the order 001, 007, 002, 004, 005, 006, 003. Spec 008 (true/false) and the importer arrived in one later commit, followed by the default-question commit.
- **Tests per spec**: `tests/test_<spec name>.py` mirrors each spec (plus `test_import_questions.py` and `test_default_questions.py`); shared fixtures in `tests/conftest.py`; run with `venv/Scripts/python -m pytest -q`.
- **Issue tracking**: GitHub issues #2-#20 cover the stories. No CI workflow exists.
- **Commit messages** are in English, with a subject line and a descriptive body, and end with a `Co-Authored-By` line for the AI assistant. Work is committed on `main`; no branching or review process is documented.
- **Documentation**: `CLAUDE.md` guides the AI assistant; this arc42 documentation is maintained with the `update-arc42` skill (currently untracked in git).
