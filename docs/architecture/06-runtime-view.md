# 6. Runtime View

All scenarios run inside one Flask process (`app/__init__.py`, `create_app`). Every `POST` first passes `security.check_csrf` (a `before_request` hook that compares `csrf_token` or the `X-CSRF-Token` header with the session). Writes use `db.transaction()`, which runs `BEGIN IMMEDIATE` and commits or rolls back. Examiner pages are guarded by `auth.examiner_required`; candidate pages under `/exam/<token>` need no login.

## Scenario 1: Examiner login with lockout

Source: `app/auth.py`, `login()`. Constants: `LOCKOUT_FAILURES = 5`, `LOCKOUT_WINDOW = 15 min`, `LOCKOUT_DURATION = 15 min`, `SESSION_MAX_AGE = 8 h`, `SESSION_IDLE_LIMIT = 60 min`.

```mermaid
sequenceDiagram
    actor E as Examiner
    participant A as auth.login (POST /login)
    participant DB as SQLite
    E->>A: email, password
    A->>DB: SELECT login_throttle (_locked_until)
    alt locked_until in the future
        A-->>E: 429 LOCKED_MESSAGE (correct password refused, lock not extended)
    else not locked
        A->>DB: SELECT examiner by normalized email
        A->>A: _verify_password (dummy hash when account missing or not active)
        alt wrong password
            A->>DB: _record_failure: upsert login_throttle (transaction)
            Note over A,DB: 5th failure in the window sets locked_until = now + 15 min
            A-->>E: 401 GENERIC_LOGIN_ERROR
        else correct password
            A->>DB: DELETE login_throttle row
            A->>DB: start_session: INSERT auth_session (id = hash of token)
            A-->>E: redirect to next (safe_next) or home, session cookie holds sid
        end
    end
```

On later requests `auth.load_user` (`before_request`) joins `auth_session` with `examiner` (status `active`), ends the session after 8 hours or 60 minutes idle, and refreshes `last_active_at` at most every 30 seconds. `POST /logout` calls `end_session`.

## Scenario 2: Adding and editing a question (versioning)

Sources: `app/questions.py` (`_add`, `edit`), `app/qbank.py` (`create_question`, `update_question`). Add routes: `/questions/multiple-choice/new`, `/questions/true-false/new`, `/questions/open/new`. Edit route: `/questions/<question_id>/edit`.

```mermaid
sequenceDiagram
    actor E as Examiner
    participant Q as questions (add, edit)
    participant B as qbank
    participant DB as SQLite
    E->>Q: GET new or edit form
    Q->>Q: issue_form_token (one-time token in session)
    E->>Q: POST form (+ base_version when editing)
    Q->>Q: consume_form_token, validate_form
    alt add
        Q->>B: create_question(kind, text, content, created_by)
        B->>DB: transaction: INSERT question (current_version = 1) + question_version 1 + mc_option / series_entry
    else edit
        Q->>B: update_question(question_id, base_version, ...)
        B->>DB: transaction: read question.current_version
        alt current_version != base_version
            B-->>Q: VersionConflict, 400 with input kept
        else content equals current version
            B-->>Q: "unchanged"
        else changed
            B->>DB: INSERT question_version base_version + 1 + options or series, UPDATE question.current_version
            B-->>Q: "updated"
        end
    end
    Q-->>E: redirect with flash
```

Earlier versions are never modified. Attempts keep the version they were given (`attempt_question.question_version`). `GET/POST /questions/<question_id>/delete` is a soft delete (`question.deleted_at`) that keeps versions, answers and results.

## Scenario 3: Inviting a candidate

Source: `app/invites.py`, `invite_new()` at `/invites/new`; mail through `mail.send_mail`.

```mermaid
sequenceDiagram
    actor E as Examiner
    participant I as invites.invite_new
    participant DB as SQLite
    participant M as mail.send_mail
    E->>I: POST name, email, form_token
    I->>I: consume_form_token, validate name and email
    I->>I: new_token()
    I->>DB: transaction: INSERT invite (status 'invited', token)
    alt IntegrityError
        I-->>E: 400 "already has an active invite"
    else saved
        I->>M: send_invite_email (link = external_url exam.welcome)
        alt MailError
            I-->>E: flash error, use Resend
        else sent
            I-->>E: flash success, redirect /invites
        end
    end
```

`POST /invites/<invite_id>/resend` sends the same link for statuses `invited` or `started`. `/invites/<invite_id>/revoke` sets `status = 'revoked'` unless the invite is already `submitted`. `GET /invites` (`invites.invite_list`) shows the personal link of every `invited` or `started` invite, built with `security.external_url`, so an examiner can open it to test the candidate's view (spec 004 FR-014); revoked and submitted invites show no link.

## Scenario 4: Taking the exam (start, autosave, resume, submit and scoring)

Sources: `app/exam.py`, `app/scoring.py`. The invite token is the only credential.

```mermaid
sequenceDiagram
    actor C as Candidate
    participant X as exam (/exam/token)
    participant S as scoring.score_attempt
    participant DB as SQLite
    C->>X: GET /exam/token (welcome)
    X-->>C: welcome page when status 'invited'
    C->>X: POST /exam/token/start
    X->>DB: transaction: re-read invite
    X->>DB: INSERT exam_attempt, attempt_question rows (shuffled, current_version, option_order), UPDATE invite status 'started'
    C->>X: GET /exam/token/q/position
    C->>X: POST /exam/token/answers/position (autosave, JSON)
    X->>DB: transaction: _validate_and_store, upsert answer
    X-->>C: saved, answered, total (or 403, 409, 422)
    Note over C,X: Resume later: GET /exam/token redirects to the first unanswered position
    C->>X: GET /exam/token/submit (review page, unanswered list)
    C->>X: POST /exam/token/submit
    X->>DB: BEGIN IMMEDIATE, re-read invite
    alt status 'revoked'
        X-->>C: 403 withdrawn
    else status 'started'
        X->>DB: UPDATE exam_attempt.submitted_at, invite status 'submitted'
        X->>S: score_attempt(db, attempt_id)
        S->>DB: INSERT question_score per question (version given), INSERT OR IGNORE attempt_result
        Note over X,DB: one transaction: submitted always means scored
    end
    X-->>C: redirect to welcome: "Exam submitted" (result only after release)
```

Questions are taken from `question` rows with `deleted_at IS NULL` at start time. Without questions the start is refused with a flash message. `POST /exam/<token>/q/<position>` (`save_and_go`) is the no-script path and navigation.

## Scenario 5: Examiner review, override and release

Source: `app/results.py`. Totals come from `scoring.attempt_totals`, which uses `COALESCE(override_score, automatic_score)`; pass means at least `PASS_PERCENT = 80` percent without rounding.

```mermaid
sequenceDiagram
    actor E as Examiner
    participant R as results
    participant DB as SQLite
    actor C as Candidate
    E->>R: GET /results/attempt_id (review_items, attempt_totals)
    E->>R: POST /results/attempt_id/questions/item_id/override (score, note, revision)
    R->>DB: transaction: check range, note, revision, confirm_released
    alt validation fails or revision differs
        R-->>E: 400 review page with errors
    else valid
        R->>DB: UPDATE question_score override_*, revision + 1
        R-->>E: redirect to review
    end
    E->>R: POST /results/attempt_id/release
    R->>DB: UPDATE attempt_result released_at, released_by
    C->>R: GET /exam/token (exam.submitted_page)
    Note over C: released_at set: exam_result.html with totals; otherwise confirmation only
```

Related routes: `/results/<attempt_id>/questions/<item_id>/override/remove`, `/results/<attempt_id>/unrelease`, `/results` (overview) and `/results.csv` (export). Overriding after release requires the `confirm_released` checkbox.

The review page colours every question: with the CSS class `full-marks` (light green, label "Full marks") when its final score equals its maximum score (spec 009), otherwise with `incorrect` (light red, label "Not fully correct"; spec 010), so there is no uncoloured question. Both are set in `result_review.html`. The final score includes overrides, so the colour follows them. Candidates never see it.

## Scenario 6: First start with default questions

Sources: `app/__init__.py`, `app/db.py` (`init_app`, `init_db`), `app/seed.py`, `app/importer.py`.

```mermaid
sequenceDiagram
    participant App as create_app
    participant D as db.init_app
    participant S as seed.seed_default_questions
    participant I as importer
    participant DB as SQLite
    App->>D: init_app
    D->>DB: init_db: apply pending MIGRATIONS (PRAGMA user_version)
    App->>S: seed_default_questions(app)
    alt SEED_DEFAULT_QUESTIONS is 0
        S-->>App: return
    else app_setting 'default_questions_loaded' exists
        S-->>App: return
    else first start
        S->>I: load_default_plan (app/data/default_questions.json)
        S->>I: apply_plan(plan)
        I->>DB: import_account, skip existing questions, qbank.create_question per new question
        S->>DB: INSERT app_setting default_questions_loaded = count
    end
```

The marker in `app_setting` prevents questions that an examiner later edited or deleted from returning on the next start.

## Error/Edge Case Scenarios

| Situation | Handling | Where |
|---|---|---|
| Wrong password, unknown email or non-active account | Same 401 message; dummy hash keeps timing equal | `auth._verify_password` |
| Account locked | 429, even for a correct password, lock not extended | `auth.login` |
| Double submit of an add, edit or invite form | One-time form token; second post only flashes "already submitted" | `security.consume_form_token` |
| Two examiners edit the same question | `VersionConflict` (400), input kept, nothing saved | `qbank.update_question` |
| Edit without changes | Outcome `unchanged`, no new version | `qbank.update_question` |
| Question edited or deleted during an exam | Attempt keeps its `question_version`; scoring uses that version | `scoring.score_attempt` |
| Double click on start | Re-read inside the transaction, one attempt | `exam.start` |
| Candidate submits while examiner revokes | Both re-read the invite in a transaction; one outcome wins | `exam.submit`, `invites.invite_revoke` |
| Autosave after revoke or submit | JSON 403 (revoked) or 409 (submitted, not started) | `exam.save_answer` |
| Invalid open-answer series on autosave | JSON 422 with message; empty answer deletes the `answer` row | `exam._validate_and_store` |
| Unknown or malformed exam token | 404 "This link is not valid", nothing revealed | `exam.not_valid` |
| Invite mail fails | Invite kept, flash error, `POST /invites/<id>/resend` | `invites.invite_new` |
| Concurrent score override | `revision` mismatch rejects the second change | `results.override` |
| Double release | "already released", released once | `results.release` |
| Exam without questions | Start refused with a message | `exam.start` |
