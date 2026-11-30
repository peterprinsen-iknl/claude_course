# 2. Architecture Constraints

## Technical Constraints

| Constraint | Explanation |
| ---------- | ----------- |
| Python 3.15 | The virtual environment `venv/` uses Python 3.15 (`CLAUDE.md`). No minimum version is pinned in `requirements.txt`. |
| Flask with server-rendered Jinja | `requirements.txt`: `Flask>=3.1`. Pages are Jinja templates in `app/templates/`; JavaScript is limited to autosave on the exam page, which also works without script (form buttons). No separate front-end build. |
| SQLite, no ORM | Stdlib `sqlite3` via `app/db.py`; file `instance/exam.sqlite` (config key `DATABASE`). Schema and `CHECK` constraints live in `app/migrations.py`. |
| Dependencies | `requirements.txt`: `Flask>=3.1`, `pytest>=9.0`, `pypdf>=5.0` (PDF import only). |
| Development OS | Windows 11 with Git Bash; venv uses the Windows layout (`venv/Scripts`). Commands: `venv/Scripts/python -m flask --app app run`, `venv/Scripts/python -m pytest -q`. |
| SMTP for real email | Mail is sent through SMTP when `MAIL_SERVER` is set (also `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_USE_TLS`, `MAIL_FROM`). Without it mails are only logged and kept in `app.extensions["outbox"]` (`app/mail.py`). Invite and set-password links depend on this. |
| Links in email | `BASE_URL` determines the host in email links; `SESSION_COOKIE_SECURE=1` is needed when served over https (`CLAUDE.md`). |
| Secrets and local state | `SECRET_KEY` from the environment, otherwise a random key stored in the instance folder (`app/__init__.py`). `instance/`, `*.sqlite`, `venv/` and `docs/source/*.pdf` are git-ignored. |
| First administrator via CLI | The web UI cannot create an administrator; use `flask --app app create-admin`. |
| Deployment | No deployment target, CI or workflow is defined: `.github/` holds only `agents/` and `skills/`. Production hosting is undecided. |

## Organizational Constraints

| Constraint | Explanation |
| ---------- | ----------- |
| Course setting | The repository is a course/lab workspace (`CLAUDE.md`, `labs.pdf`). `labs.pdf` is the source of truth for lab instructions. |
| Spec-first workflow | Story map (`docs/product/story-map.md`) -> spec (`docs/specs/NNN-*.md`, written with the `/spec` skill in `.claude/skills/spec`) -> implementation and tests. All eight specs (001-008) are implemented. |
| Skills and agents | Project skills in `.claude/skills/` (`spec`, `story-mapping`, `update-arc42`); counterparts in `.github/skills/spec/` and `.github/agents/story-mapping.md` (`update-arc42` exists only in `.claude/skills/`). |
| Who decides | The product owner decides scope and domain rules (e.g. he chose to publish the IWF 2026 dataset with the code, `CLAUDE.md`). Git user: `peterprinsen`. |
| Issue tracking | GitHub issues #2-#20 cover the stories; a GitHub MCP server is configured in `.mcp.json` (token from `GITHUB_PAT`). |
| Third-party content | The 101 default questions are IWF material (`app/data/default_questions.json`); source PDFs in `docs/source/` are not committed. |

## Conventions

| Convention | Explanation |
| ---------- | ----------- |
| English only | Questions, screens, messages and emails are in English (`<html lang="en">` in `app/templates/base.html`). |
| Story numbers | `US-005` is always story 005; stories 004 and 006 were removed, so there are gaps. Never renumber. |
| Spec numbers | `docs/specs/NNN-kebab-title.md`, independent of story numbers; each spec lists its stories in its Overview table. |
| Test naming | One test file per spec, named after it: `tests/test_<spec_title_with_underscores>.py` (e.g. `test_add_true_false_question.py` for spec 008). Extra files: `test_default_questions.py`, `test_import_questions.py`. Fixtures in `tests/conftest.py`. |
| Append-only migrations | `app/migrations.py` is an ordered list (M1..M8); `PRAGMA user_version` records how many are applied. Never edit a committed migration; append a new one. |
| Transactions | Multi-statement writes use `transaction()` from `app/db.py` (connection is in autocommit mode). |
| Module naming | One flat module per area in `app/` (`qbank.py`, `invites.py`, `exam.py`, ...), each a Flask blueprint or helper registered in `create_app`. |
| Versioned questions | Edits create a new `question_version`; deletes are soft deletes. |
| No lint | No linter or formatter is configured. |
