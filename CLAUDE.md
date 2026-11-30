# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository state

This is a course/lab workspace. The product is defined in specs; implementation is in progress (see Implementation status). It contains:

- `app/` — the Flask application (`create_app` in `app/__init__.py`; SQLite via `app/db.py`; templates in `app/templates/`).
- `tests/` — pytest acceptance tests, named after the spec they cover.

- `labs.pdf` — the lab instructions for the course (the commit message calls it "pdf met instructies"). Treat it as the source of truth for what to build; read it before starting any lab. Note that PDF page rendering needs `pdftoppm` (poppler), which is not installed on this machine.
- `docs/product/story-map.md` — the numbered user story map for the product (see below).
- `docs/specs/` — one spec per feature, written with `/spec`.
- `docs/architecture/` — arc42 documentation; still empty templates.
- `venv/` — a Python 3.15 virtual environment (Windows layout: `venv/Scripts`, not `venv/bin`). It is excluded from git via `.gitignore` (together with `.claude/settings.local.json`).

Stack: Python + Flask + SQLite (stdlib `sqlite3`, no ORM), server-rendered Jinja templates, pytest.

Commands (from the repo root):

- Run tests: `venv/Scripts/python -m pytest -q`
- Run the app: `venv/Scripts/python -m flask --app app run` (the SQLite file is created in `instance/`, which is git-ignored)
- Install dependencies: `venv/Scripts/python -m pip install -r requirements.txt`

There is no lint command.

Implementation status and conventions:

- Implemented: specs 001-009. Spec 010 (story 022, red highlight) is specified but not implemented yet; it is planned for the branch `feature/highlighting` and changes spec 009's rule for non-green questions. True/false questions reuse `mc_option` (two options, `question.type = 'true-false'`); use `qbank.is_choice(kind)` for anything that treats multiple-choice and true/false alike. Spec 003 (edit/delete) is in `app/questions.py` + `qbank.update_question`: an edit creates a new `question_version` (optimistic locking on `base_version`), delete is a soft delete. Details per spec: 001 (add multiple-choice question), 002 (add open number-series question) 004 (invite and revoke candidates; `app/invites.py`) and 007 (login and accounts). 005 (take the exam) and 006 (scoring and results: `app/scoring.py` scores at submit time in the same transaction, `app/results.py` has the overview, CSV export, review/override and release; the pass mark is the constant `PASS_PERCENT = 80`). Candidates reach the exam only via `/exam/<token>` (`app/exam.py`): all state is server-side, the question version/order/option order are fixed in `attempt_question` at start, and the page script autosaves through `/exam/<token>/answers/<n>` while the form buttons work without script. Questions are versioned (`question`, `question_version`, `mc_option`, `series_entry`; `app/qbank.py`), so later specs can refer to the exact version a candidate was given. Open-question scoring is in `app/series.py`.
- **Auth** (spec 007): `app/auth.py` has login, server-side sessions (8 h max / 60 min idle), lockout and the decorators `@examiner_required` / `@admin_required`; `current_user()` gives the acting examiner. `app/accounts.py` handles adding/removing examiners and the set-password link. Candidates have no account and never touch this code.
- **First administrator**: `venv/Scripts/python -m flask --app app create-admin` (prompts for name, email, password). Nothing in the web UI can create an administrator.
- **Migrations**: `app/migrations.py` is an ordered list; `PRAGMA user_version` records how many are applied. Append new migrations, never edit committed ones. Use `transaction()` from `app/db.py` for multi-statement writes (the connection is in autocommit mode).
- **Email**: `app/mail.py`. Without `MAIL_SERVER` mail is only logged and kept in `app.extensions["outbox"]` (tests read it). Set `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM`, `MAIL_USE_TLS=1` for real delivery, `BASE_URL` for the host used in email links, and `SESSION_COOKIE_SECURE=1` when served over https.
- **Default questions**: a new database starts with the 101 questions of the IWF Technical Officials' Examination 2026 (`app/data/default_questions.json`, loaded once by `app/seed.py` and remembered in the `app_setting` table, so deleted questions do not come back). Set `SEED_DEFAULT_QUESTIONS=0` to start with an empty bank (the tests do). The file is generated from the IWF PDFs with `flask export-default-questions --questions <q.pdf> --answers <a.pdf>`; the dataset is IWF material that the product owner chose to publish with the code.
- **Importing the IWF exam**: `venv/Scripts/python -m flask --app app import-questions --questions <questions.pdf> --answers <answers.pdf> [--dry-run] [--examiner EMAIL]` (code in `app/importer.py`). It loads multiple-choice, true/false and the "List the N bodyweight categories" questions with the official answers, lists what it skipped (fill-in, table and protocol questions) and can be re-run without creating duplicates. Questions are credited to a non-login "Question import" account unless `--examiner` is given. The source PDFs live in `docs/source/` and are git-ignored; only the generated JSON is committed.
- **Tests**: `tests/conftest.py` provides `app`, `client`, `examiner_client`, `admin_client`, `make_examiner`, `outbox`, `query` and `fake_clock`. CSRF is disabled in tests except where a test enables it. Use `app.test_cli_runner()` for CLI tests, not `click.testing.CliRunner`.
- Domain rules (3 options, one correct, unique options, length limits) are validated in `app/qbank.py` and enforced again by the SQLite schema in `app/migrations.py`.

## Product: TCRR referee exam

A remote online exam for new referees of the Nederlandse Gewichthefbond, on the IWF TCRR (Technical Competition Rules and Regulations). Two kinds of users: examiners (including administrators, who are examiners with extra rights) and candidates (invited by email, no account, one attempt per unique link).

Domain decisions that hold across specs:

- **Everything is in English**: questions, screens, messages and emails.
- **Question types**: multiple-choice (exactly 3 options of max 400 characters, one correct, worth 1 point), true/false (spec 008: a statement with the options True and False, worth 1 point, never shuffled) and open number-series (a series of whole numbers with optional `+`, e.g. `60, 65, 70, 70+`; worth 4 points, minus 1 per wrong, missing or extra entry, order ignored; an unanswered open question scores 4 minus its number of correct entries).
- **Exam**: all questions, shuffled per candidate, no time limit, autosaved, one attempt, no expiry on the link. A submitted exam cannot be reopened.
- **Results**: scored automatically; examiners can override a question score with a note and must release the result before the candidate sees it. The pass mark is fixed at 80%.
- **Question edits** apply to exams started afterwards; answers keep the question version they were given. Deleted questions cannot be restored.
- **Examiner accounts**: created by an administrator; no password reset and no promotion to administrator.

## Story map and specs

- Story numbers are stable identifiers shared with the specs (`US-005` is always story 005). Stories 004 and 006 were removed from the map, so the numbering has gaps; do not renumber.
- Spec numbers are independent of story numbers. Each spec lists the stories it covers in its Overview table.

| Spec | Stories | Feature |
| ---- | ------- | ------- |
| 001 | 001 | Add multiple-choice question |
| 002 | 002 | Add open number-series question |
| 003 | 003 | Edit and delete questions |
| 004 | 005, 007 | Invite and revoke candidates |
| 005 | 008-011 | Take the exam |
| 006 | 012-017 | Scoring, review and results |
| 007 | 018, 019 | Examiner login and accounts |
| 008 | 020 | Add true/false question |
| 009 | 021 | Highlight correctly answered questions in the review |
| 010 | 022 | Highlight incorrectly answered questions in red (specified, not implemented yet) |

When a decision changes, update the story map and every spec that mentions it (specs cross-reference each other).

## Environment

- Platform: Windows 11 with Git Bash. Activate the venv with `source venv/Scripts/activate`.
- Install dependencies with `venv/Scripts/python -m pip install <pkg>`.
