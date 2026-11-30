# 5. Building Block View

All code lives in the single Python package `app/` (Flask application factory `create_app` in `app/__init__.py`). There is one deployable unit; the building blocks below are groups of modules. Dependencies are derived from the `import` lines of each module.

## Level 1: Overall System

```mermaid
flowchart TD
    init["__init__ (create_app)"]
    subgraph Web["Web layer (blueprints)"]
        auth
        accounts
        questions
        invites
        exam
        results
    end
    subgraph Domain["Domain logic"]
        qbank
        scoring
        series
    end
    subgraph Platform["Platform"]
        db
        migrations
        security
        clock
        mail
    end
    subgraph Setup["Import and seeding"]
        importer
        seed
        cli
    end

    init --> Web
    init --> db
    init --> security
    init --> seed
    init --> cli
    accounts --> auth
    invites --> auth
    invites --> accounts
    questions --> auth
    results --> auth
    cli --> auth
    questions --> qbank
    exam --> qbank
    results --> qbank
    scoring --> qbank
    importer --> qbank
    exam --> scoring
    results --> scoring
    qbank --> series
    scoring --> series
    exam --> series
    results --> series
    importer --> series
    seed --> importer
    cli --> importer
    db --> migrations
    accounts --> mail
    invites --> mail
    auth --> security
    accounts --> security
    invites --> security
    questions --> security
```

Not drawn, to keep the diagram readable: every module that touches the database imports `db` (`get_db`, `transaction`), and `accounts`, `auth`, `exam`, `importer`, `invites`, `qbank`, `results` and `cli` import `clock`. `mail` and `clock` import nothing from `app/`; `security`, `series` and `migrations` also have no `app/` imports (`security` only uses Flask).

| Building block | Modules | Description |
| -------------- | ------- | ----------- |
| Application assembly | `app/__init__.py` | `create_app`: configuration from environment variables (`DATABASE`, `BASE_URL`, `SECRET_KEY`, `CSRF_ENABLED`, `SEED_DEFAULT_QUESTIONS`, `SESSION_COOKIE_*`, `MAIL_*`), `before_request` hooks (`auth.load_user`, `security.check_csrf`), navigation context processor, `Cache-Control: no-store` for examiner pages, HSTS header when `SESSION_COOKIE_SECURE`, error handlers 400/403/404, blueprint registration, route `/` (`home`). |
| Authentication | `auth.py`, `accounts.py` | Examiner login and server-side sessions; administrator manages examiners and set-password links. |
| Question bank | `qbank.py`, `questions.py`, `series.py` | Versioned question storage and validation; pages to add, edit and delete questions; number-series parsing. |
| Invites | `invites.py` | Examiner invites a candidate by email, resends or revokes the invite. |
| Exam taking | `exam.py` | Candidate flow under `/exam/<token>`; no account. |
| Scoring and results | `scoring.py`, `results.py` | Scores at submit, pass/fail, overview, CSV export, review, override, release. |
| Persistence | `db.py`, `migrations.py` | SQLite connection, `transaction`, migration runner. |
| Cross-cutting helpers | `security.py`, `clock.py`, `mail.py` | Tokens, CSRF, one-time form tokens, safe redirects; time source; SMTP or in-memory outbox. |
| Import and seeding | `importer.py`, `seed.py`, `cli.py`, `data/default_questions.json` | IWF exam PDF import, one-time loading of the default question set, `flask` CLI commands. |
| Presentation | `app/templates/` | Server-rendered Jinja pages, all extending `base.html`. Small JavaScript (inline `<script>`) in `exam_question.html`, `exam_review.html`, `exam_welcome.html`, `invite_new.html`, `question_form.html`. No `static/` folder exists. |

## Level 2: Component Details

### Authentication (`auth.py`, `accounts.py`)

Purpose: only active examiners reach examiner pages; the administrator controls who is an examiner.

| Item | Detail |
| ---- | ------ |
| Routes | `auth`: `/login`, `/logout`. `accounts`: `/examiners/new`, `/examiners/<id>/remove`, `/set-password/<token>`, resend (`examiner_resend`), list (`examiner_list`, linked as "Examiners" for administrators only). |
| Key functions | `auth.load_user` (resolves `g.user` from the `sid` cookie and `auth_session`), `start_session`, `end_session`, `end_all_sessions`, `examiner_required`, `admin_required`, `current_user`, `hash_password`, `password_error`, `normalize_email`; `accounts.create_set_password_link`, `send_set_password_email`, `validate_new_examiner`. |
| Rules in code | Session max age 8 h, idle limit 60 min, lockout after 5 failures in 15 min for 15 min (`LOCKOUT_*`), minimum password length 12, dummy hash against account enumeration. Only the session id hash (`hash_token`) is stored. |
| Tables | `examiner`, `auth_session`, `set_password_link`, `login_throttle`. |
| Interfaces | Decorators used by `questions`, `invites`, `results`, `accounts`; `normalize_email`, `hash_password`, `password_error` used by `cli`; `mail.send_mail` for set-password emails. The first administrator is created only by `flask create-admin`. |

### Question bank (`qbank.py`, `questions.py`, `series.py`)

Purpose: store questions as immutable versions so an attempt always shows and scores the version the candidate was given.

| Item | Detail |
| ---- | ------ |
| Routes (`questions`) | `/questions` (`question_list`), `/questions/multiple-choice/new`, `/questions/true-false/new`, `/questions/open/new`, `/questions/<id>/edit`, `/questions/<id>/delete`. |
| Key functions (`qbank`) | `validate_multiple_choice`, `validate_true_false`, `validate_open`, `create_question`, `update_question` (raises `VersionConflict` on a stale `base_version`), `delete_question`, `load_version`, `load_current`, `list_questions`, `answered_count`, `is_choice`, `max_score`. |
| Key functions (`series`) | `parse_series`, `format_series`, `score_open_answer`, `count_errors`; constant `OPEN_QUESTION_POINTS`. |
| Tables | `question`, `question_version`, `mc_option`, `series_entry`. |
| Interfaces | `qbank` is the only writer of question tables besides `importer` (which calls `qbank`); used by `exam`, `scoring`, `results`, `importer`. Forms are protected by one-time form tokens (`security.issue_form_token` / `consume_form_token`). |

### Exam taking (`exam.py`)

Purpose: the candidate flow, reached only through the personal invite link; state is kept on the server so the link resumes on any device; correct answers are never sent to the browser (module docstring).

| Item | Detail |
| ---- | ------ |
| Routes | `GET /exam/<token>` (`welcome`), `POST /exam/<token>/start`, `GET /exam/<token>/q/<position>`, `POST /exam/<token>/answers/<position>` (autosave, JSON), `POST /exam/<token>/q/<position>` (save and go), `GET`/`POST /exam/<token>/submit`. |
| Key functions | `find_invite`, `active_exam`, `get_attempt`, `attempt_questions`, `start` (creates the attempt and its question snapshot), `_validate_and_store`, `submit` (calls `scoring.score_attempt`). |
| Tables | `invite`, `exam_attempt`, `attempt_question`, `answer`. |
| Interfaces | Uses `qbank.load_version`, `scoring`, `series`; no dependency on `auth` (candidates have no account). |

### Invites (`invites.py`)

Routes `/invites`, `/invites/new`, `/invites/<id>/resend`, `/invites/<id>/revoke`. Creates the `invite` row with a token (`security.new_token`), emails the link (`send_invite_email`, `mail.send_mail`, `security.external_url`). Examiner-only (`examiner_required`).

### Scoring and results (`scoring.py`, `results.py`)

Purpose: compute scores at submit and let examiners review, adjust and release results.

| Item | Detail |
| ---- | ------ |
| `scoring` | `score_attempt(db, attempt_id)` writes one `question_score` per attempt question (against the stored version) and an `attempt_result` row; `summarize` and `attempt_totals` compute totals and pass/fail; `PASS_PERCENT = 80`, fixed, compared without rounding. |
| `results` routes | `GET /results` (`overview`, filter and sort), `GET /results.csv` (`export`, `csv_safe`), `GET /results/<attempt_id>` (`review`; questions whose final score equals the maximum get the CSS class `full-marks` (light green), all others `incorrect` (light red), in `result_review.html`, specs 009 and 010), `POST .../questions/<item_id>/override` and `.../override/remove`, `POST .../release` and `.../unrelease`. |
| Tables | `question_score` (`automatic_score`, `override_score`), `attempt_result`. |
| Interfaces | `scoring` is called by `exam` (at submit) and `results` (totals); `results` is examiner-only. |

### Persistence and migrations (`db.py`, `migrations.py`)

| Item | Detail |
| ---- | ------ |
| `db.get_db` | One `sqlite3` connection per request in `flask.g`, `isolation_level=None`, `row_factory = sqlite3.Row`, `PRAGMA foreign_keys = ON`, `busy_timeout = 5000`. |
| `db.transaction` | Context manager: `BEGIN IMMEDIATE`, `COMMIT` or `ROLLBACK` on exception. |
| `db.init_db` / `init_app` | Run at app start; applies `MIGRATIONS[user_version:]`, each in its own transaction, then sets `PRAGMA user_version`. Migrations in `NO_FOREIGN_KEYS` (currently `{7}`) run with foreign keys off and are checked with `PRAGMA foreign_key_check`. |
| `migrations.py` | `M1`..`M8` (append-only; "never edit a committed migration"): M1 questions, M2 accounts and sessions, M3 series and versioned questions, M4 invites, M5 exam taking, M6 scores and results, M7 true/false questions, M8 `app_setting`. |
| Storage | SQLite file from config `DATABASE` (default `instance/exam.sqlite`). |

### Import and seeding (`importer.py`, `seed.py`, `cli.py`)

| Item | Detail |
| ---- | ------ |
| `importer` | `read_pdf_text` (pypdf), `parse_questions`, `parse_answers`, `build_plan` (returns `Plan` of `PlanItem`s and skipped questions), `apply_plan` (idempotent: skips existing questions; credits a service account or `--examiner`), `plan_to_data` / `plan_from_data`, `load_default_plan` (reads `app/data/default_questions.json`, `DEFAULT_QUESTIONS_PATH`). Writes through `qbank`. |
| `seed` | `seed_default_questions(app)`, called from `create_app`: loads the default set once, remembered in `app_setting` key `default_questions_loaded`; skipped when `SEED_DEFAULT_QUESTIONS` is false. |
| `cli` | `register(app)` adds `flask create-admin`, `flask import-questions` (`--questions`, `--answers`, `--examiner`, `--dry-run`) and `flask export-default-questions` (`--out`, `--source`). |

## Level 3: Internal Structure (if needed)

Not needed: the modules are small (13 to 350 lines each) and fully described at level 2. Sub-structure worth knowing in `exam.py` and `results.py` is limited to private helpers (`_save`, `_render_question`, `_review_with_error`).
