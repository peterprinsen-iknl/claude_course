# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository state

This is a course/lab workspace. The product is defined in specs; implementation has started (spec 001 only). It contains:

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

- Implemented: spec 001 (add multiple-choice question) at `/questions/multiple-choice/new`.
- **Placeholder auth**: real examiner login (spec 007) is not built. `app/auth.py` provides `current_user()` and `@examiner_required`, backed by a dev-only session role set at `/dev/login/<examiner|administrator|candidate>` (enabled by the `DEV_LOGIN` config). Replace that module when implementing spec 007; other code should only use `current_user()` / `examiner_required`.
- Domain rules (3 options, one correct, unique options, length limits) are checked in `app/questions.py` and enforced again by the SQLite schema in `app/db.py`.

## Product: TCRR referee exam

A remote online exam for new referees of the Nederlandse Gewichthefbond, on the IWF TCRR (Technical Competition Rules and Regulations). Two kinds of users: examiners (including administrators, who are examiners with extra rights) and candidates (invited by email, no account, one attempt per unique link).

Domain decisions that hold across specs:

- **Everything is in English**: questions, screens, messages and emails.
- **Question types**: multiple-choice (exactly 3 options, one correct, worth 1 point) and open number-series (a series of whole numbers with optional `+`, e.g. `60, 65, 70, 70+`; worth 4 points, minus 1 per wrong, missing or extra entry, order ignored).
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

When a decision changes, update the story map and every spec that mentions it (specs cross-reference each other).

## Environment

- Platform: Windows 11 with Git Bash. Activate the venv with `source venv/Scripts/activate`.
- Install dependencies with `venv/Scripts/python -m pip install <pkg>`.
