# 3. System Scope and Context

## Business Context

The system is the remote online exam for new referees of the Nederlandse Gewichthefbond on the IWF TCRR. Examiners and administrators manage questions, invites and results; candidates take the exam through a personal invite link and have no account. An administrator is an examiner with extra rights (manages examiner accounts, `app/accounts.py`).

```mermaid
flowchart LR
    Candidate["Candidate (invite link, no account)"]
    Examiner["Examiner"]
    Admin["Administrator"]
    IWF["IWF exam PDFs (questions + answer key)"]
    Mail["Email recipients (candidates, examiners)"]
    System["TCRR referee exam"]

    Candidate -- "answers, submit" --> System
    System -- "questions, confirmation, released result" --> Candidate
    Examiner -- "questions, invites, overrides, release" --> System
    System -- "results overview, CSV, review" --> Examiner
    Admin -- "examiner accounts + examiner tasks" --> System
    IWF -- "question text and answer key" --> System
    System -- "invite and set-password mails" --> Mail
```

| Communication Partner | Inputs (to the system) | Outputs (from the system) |
| --------------------- | ---------------------- | ------------------------- |
| Candidate | Opens `/exam/<token>`, starts, answers questions (autosave), submits | Welcome page, questions, "Exam submitted" confirmation; the result only after an examiner released it (`attempt_result.released_at`) |
| Examiner | Logs in; adds, edits, deletes questions; creates, resends, revokes invites; overrides question scores; releases or unreleases results | Question bank, invite list (with the personal link of each active invite), results overview, CSV export (`/results.csv`), per-attempt review |
| Administrator | Everything an examiner can do, plus adding, removing and resending set-password mails for examiners | Examiner list; the first administrator is created only on the command line (`flask create-admin`) |
| Source of the exam questions: IWF Technical Officials' Examination (PDF pair, questions and answers) | Read by `flask import-questions` / `flask export-default-questions`; the 101 IWF 2026 questions are shipped as `app/data/default_questions.json` and loaded once on a new database (`app/seed.py`) | Nothing is sent back |
| Email recipients | None (no inbound mail) | Candidate: invitation with personal link ("Your invitation for the TCRR referee exam", `app/invites.py`). Examiner: set-password link, valid 48 hours, single use (`app/accounts.py`). No result mails are sent. |

## Technical Context

```mermaid
flowchart LR
    Browser["Browser (examiner, administrator, candidate)"]
    App["Flask app (create_app)"]
    DB[("SQLite file instance/exam.sqlite")]
    SMTP["SMTP server (MAIL_SERVER)"]
    Outbox["app.extensions outbox + log"]
    CLI["flask CLI (cli.py)"]
    PDF["IWF exam PDFs"]
    JSON["app/data/default_questions.json"]

    Browser -- "HTTP, HTML forms, small JS autosave" --> App
    App -- "sqlite3" --> DB
    App -- "smtplib" --> SMTP
    App -. "no MAIL_SERVER" .-> Outbox
    CLI -- "pypdf" --> PDF
    CLI --> App
    CLI -- "writes" --> JSON
    App -- "reads once (seed)" --> JSON
```

| Technical Interface | Description |
| ------------------- | ----------- |
| HTTP from browsers | Server-rendered Jinja pages. Examiner and administrator routes (`/login`, `/questions`, `/invites`, `/results`, `/results.csv`, `/examiners`) use a server-side session cookie (`SESSION_COOKIE_HTTPONLY`, `SESSION_COOKIE_SAMESITE=Lax`, `SESSION_COOKIE_SECURE` via env) and CSRF checks (`security.check_csrf`). Candidate routes live under `/exam/<token>` and are authorised by the token alone. The app itself serves plain HTTP (`flask run`); HTTPS termination is not part of the repository, only the `Strict-Transport-Security` header and secure cookie flag when `SESSION_COOKIE_SECURE=1`. Maps to: all human partners. |
| SMTP (`app/mail.py`) | `smtplib.SMTP` with optional STARTTLS and login, 10 s timeout. Config: `MAIL_SERVER`, `MAIL_PORT` (25), `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_USE_TLS`, `MAIL_FROM` (`exam@localhost`). Failures raise `MailError`. Link base URL from `BASE_URL`. Without `MAIL_SERVER` mails are only logged and kept in `app.extensions["outbox"]`. Maps to: email recipients. |
| SQLite file | `instance/exam.sqlite` (`DATABASE`), accessed with stdlib `sqlite3` in `app/db.py`; schema created by migrations in `app/migrations.py`. Also `instance/secret_key` when `SECRET_KEY` is not set in the environment. |
| PDF files (CLI) | `flask import-questions --questions <pdf> --answers <pdf> [--examiner] [--dry-run]` reads local PDFs with `pypdf` (`importer.read_pdf_text`) and writes questions to the database. `flask export-default-questions` writes `app/data/default_questions.json`. Maps to: IWF question source. |
| Command line | `flask --app app create-admin` creates the first administrator (not possible through the web UI). |
| Not present | No external API, no inbound email, no authentication provider, no CI workflow (`.github/` holds agents and skills only). |
