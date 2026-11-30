# 7. Deployment View

## Infrastructure Level 1

The repository contains no deployment tooling. The only documented way to run the system is the Flask development server on a single machine (the course workstation: Windows 11, Git Bash, Python venv in `venv/`). Everything runs in one operating-system process; there is no separate database server, worker or queue.

```mermaid
flowchart LR
    Browser["Browser (examiner or candidate)"] -- HTTP --> Flask["Flask process: app (create_app)"]
    Flask -- sqlite3 --> DB[("instance/exam.sqlite")]
    Flask -- reads/creates --> Key["instance/secret_key"]
    Flask -- "SMTP (only if MAIL_SERVER set)" --> SMTP["SMTP server"]
    CLI["flask CLI: create-admin, import-questions, export-default-questions"] --> DB
```

| Node | Description |
| ---- | ----------- |
| Browser | Examiners, administrators and candidates (candidates via `/exam/<token>`); plain HTTP unless something in front of the app provides HTTPS. |
| Flask process | Started with `venv/Scripts/python -m flask --app app run`. Serves all blueprints and runs migrations and default-question seeding at startup (`db.init_app`, `seed.seed_default_questions`). |
| `instance/exam.sqlite` | SQLite database (config `DATABASE`); schema versioned with `PRAGMA user_version` through migrations M1..M8 in `app/migrations.py`. Created on first start. |
| `instance/secret_key` | 64 hex characters, generated on first start when env `SECRET_KEY` is not set. |
| SMTP server | Optional external node for invite and set-password emails. Without `MAIL_SERVER` mails are only logged and kept in `app.extensions["outbox"]` (in memory, lost on restart). |

## Infrastructure Level 2 (if needed)

### Commands

| Purpose | Command |
| ------- | ------- |
| Activate venv | `source venv/Scripts/activate` |
| Install dependencies | `venv/Scripts/python -m pip install -r requirements.txt` (Flask>=3.1, pytest>=9.0, pypdf>=5.0) |
| Run | `venv/Scripts/python -m flask --app app run` |
| Create first administrator | `flask --app app create-admin` (prompts for name, email, password; the only way to create the first account) |
| Import IWF exam PDFs | `flask --app app import-questions --questions <pdf> --answers <pdf> [--examiner EMAIL] [--dry-run]` (needs pypdf) |
| Export default questions | `flask --app app export-default-questions` (writes `app/data/default_questions.json`) |
| Tests | `venv/Scripts/python -m pytest -q` |

### Files and persistence

- `instance/` is created by `create_app` and is excluded from git (`.gitignore`: `instance/`, `*.sqlite`, `exam.sqlite`, `secret_key`).
- All state lives in `instance/exam.sqlite`. No backup, restore or retention procedure exists in the repository.
- Migrations run automatically at startup; there is no separate migrate command and no downgrade path (migrations are append-only).
- On a new database the 101 questions in `app/data/default_questions.json` are loaded once, unless `SEED_DEFAULT_QUESTIONS=0`.
- If `instance/secret_key` is lost or `SECRET_KEY` changes, Flask session cookies become invalid (server-side examiner sessions are kept in table `auth_session`).

### Environment variables and config keys

Read in `create_app` (`app/__init__.py`):

| Variable / config key | Default | Meaning |
| --------------------- | ------- | ------- |
| `SECRET_KEY` | `instance/secret_key` (random, created on first start) | Flask session signing key. |
| `DATABASE` (config only, no env var) | `instance/exam.sqlite` | SQLite file path. |
| `BASE_URL` | unset | Prefix for absolute links in emails (`security.external_url`). When unset the request Host header is used, so set it in any real deployment. |
| `SEED_DEFAULT_QUESTIONS` | `1` | `0` skips loading the default question set. |
| `SESSION_COOKIE_SECURE` | off; on only when env equals `1` | Marks the session cookie Secure and adds `Strict-Transport-Security: max-age=31536000` to every response. |
| `MAIL_SERVER` | unset | SMTP host. Unset means no mail is sent (log and outbox only). |
| `MAIL_PORT` | `25` | SMTP port. |
| `MAIL_USERNAME`, `MAIL_PASSWORD` | unset | SMTP login, attempted only when `MAIL_USERNAME` is set. |
| `MAIL_USE_TLS` | off; on only when env equals `1` | Calls STARTTLS (no implicit-TLS/SMTPS option). |
| `MAIL_FROM` | `exam@localhost` | Sender address. |

Fixed in code: `SESSION_COOKIE_HTTPONLY=True`, `SESSION_COOKIE_SAMESITE="Lax"`, `CSRF_ENABLED=True`, SMTP timeout 10 s. Test-only keys passed via `create_app(test_config)`: `CSRF_ENABLED`, `MAIL_FAIL`, `PASSWORD_HASH_METHOD` (default `scrypt`).

### Mail and HTTPS requirements

- Mail: invites, resends and set-password links need a working SMTP server in production. Delivery failure raises `MailError` (see `app/mail.py`); there is no retry queue.
- HTTPS: the app does not terminate TLS and does not redirect HTTP to HTTPS. Spec 007 NFR-003 requires login and set-password pages to be served only over an encrypted connection, so production needs an external TLS-terminating reverse proxy plus `SESSION_COOKIE_SECURE=1` and `BASE_URL=https://...`. No proxy configuration is in the repository, and no `X-Forwarded-*` handling (e.g. `ProxyFix`) exists in the code.

### What does not exist

No Dockerfile, no production WSGI server config (gunicorn, waitress), no reverse-proxy config, no process supervisor or service definition, no CI/CD (`.github/` holds only `agents/story-mapping.md` and `skills/spec/`; there are no workflows), no infrastructure-as-code, no monitoring, and no backup scripts. `flask run` is the Flask development server and is not intended for production. Production hosting is undecided in the repository.

## Mapping: Building Blocks to Infrastructure

| Building Block | Infrastructure Node |
| -------------- | ------------------- |
| `app/__init__.py`, blueprints (`auth`, `accounts`, `questions`, `invites`, `exam`, `results`), `templates/` | Flask process |
| `db.py`, `migrations.py`, `qbank.py`, `scoring.py`, `series.py`, `seed.py` | Flask process (data in `instance/exam.sqlite`) |
| `security.py`, `clock.py` | Flask process (secret in `instance/secret_key`) |
| `mail.py` | Flask process; SMTP server when `MAIL_SERVER` is set |
| `cli.py`, `importer.py` | `flask` CLI process on the same host, same `instance/exam.sqlite`; `importer.py` reads PDFs from local paths |
| `data/default_questions.json` | Read by the Flask process at first start of a new database |
