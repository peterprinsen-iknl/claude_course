# 12. Glossary

Terms are in alphabetical order. "Where" points to the place in the repository where the term is defined or used most.

| Term | Definition | Where |
| ---- | ---------- | ----- |
| Administrator | An examiner with extra rights: manages examiner accounts; role value `administrator` in `examiner.role`. | `app/auth.py` (`admin_required`), `app/accounts.py`, `flask create-admin` in `app/cli.py` |
| Answer | The candidate's stored response to one attempt question: a selected option or a list of entries; no row means unanswered. | table `answer`, `app/exam.py` |
| Attempt | One candidate's run through the exam, started from an invite (one attempt per invite). | table `exam_attempt`, `app/exam.py` |
| Attempt question | A question as presented to one candidate: version, order and option order are fixed when the attempt starts. | table `attempt_question`, `app/exam.py` |
| Attempt result | One row per submitted attempt holding the release state; totals are derived, never stored. | table `attempt_result`, `app/scoring.py`, `app/results.py` |
| Autosave | Saving an answer while the candidate works, via a small piece of JavaScript posting to the answers route. | `POST /exam/<token>/answers/<position>` in `app/exam.py` |
| Automatic score | The score computed by the system for one question at submit time. | `question_score.automatic_score`, `score_attempt` in `app/scoring.py` |
| Candidate | A person taking the exam through a personal invite link; has no account. | `app/exam.py`, `app/invites.py`, table `invite` |
| Create-admin | CLI command that creates the first administrator. | `flask --app app create-admin`, `app/cli.py` |
| CSRF token | Per-session token checked on state-changing requests. | `csrf_token`, `check_csrf` in `app/security.py` |
| Default questions | The 101 IWF 2026 questions shipped in `app/data/default_questions.json` and loaded once into an empty database. | `app/seed.py`, `app/importer.py` (`load_default_plan`), config `SEED_DEFAULT_QUESTIONS` |
| Entry | One item of a number series: a whole number with an optional `+`; `70` and `70+` are different entries. | `app/series.py` (`ENTRY_PATTERN`), table `series_entry` |
| Examiner | A logged-in user who manages questions, invites and results; role value `examiner`. | `app/auth.py` (`examiner_required`), table `examiner` |
| Form token | One-time token in a form that prevents double submission. | `issue_form_token`, `consume_form_token` in `app/security.py` |
| Import account | Service account "Question import" (`question-import@invalid`) credited for imported questions by default. | `app/importer.py` |
| Full marks | A question whose final score equals its maximum score; light green on the review page. | `app/templates/result_review.html` (`full-marks`), spec 009 |
| Invite | A personal exam link for one candidate (name, email, token) with status `invited`, `started`, `submitted` or `revoked`; at most one active invite per email. | table `invite`, `app/invites.py` |
| Lockout | Temporary block of login after 5 failed attempts within 15 minutes, lasting 15 minutes. | `LOCKOUT_*` in `app/auth.py`, table `login_throttle` |
| Maximum score | Points a question can earn: 1 for multiple-choice and true/false, 4 for open questions. | `max_score` in `app/qbank.py`, `question_score.max_score` |
| Migration | Numbered, append-only schema step (M1..M8), version kept in `PRAGMA user_version`. | `app/migrations.py`, `app/db.py` |
| Multiple-choice | Question kind (`multiple-choice`) with 3 options, exactly one correct. | `app/qbank.py` (`OPTION_COUNT`), table `mc_option` |
| Not fully correct | A question whose final score is below its maximum score (wrong, unanswered or partly correct); light red on the review page. | `app/templates/result_review.html` (`incorrect`), spec 010 |
| Number series | The correct answer of an open question: up to 10 distinct entries, order ignored. | `app/series.py` (`MAX_ENTRIES`), table `series_entry` |
| Open question | Question kind (`open-number-series`) answered with a number series; scored 4 minus errors, never below 0. | `app/qbank.py` (`OPEN`), `app/series.py` (`score_open_answer`) |
| Outbox | In-memory list of sent mails used when no SMTP server is configured. | `app.extensions["outbox"]`, `app/mail.py` |
| Override | An examiner's manual replacement of an automatic score, with a mandatory note (max 1000 characters); can be removed. | `question_score.override_score`, `override_note`, `app/results.py` |
| Pass mark | Fixed 80% of the maximum total; compared without rounding, so exactly 80% passes. | `PASS_PERCENT`, `summarize` in `app/scoring.py` |
| Question | An item in the question bank, identified by id, with a kind and a current version; deletion is soft (`deleted_at`). | table `question`, `app/qbank.py`, `app/questions.py` |
| Question version | An immutable snapshot of a question's text and content; editing creates a new version, and attempts keep the version they were given. | table `question_version`, `app/qbank.py` (`update_question`, `load_version`) |
| Release | The examiner action that makes a result visible to the candidate; can be undone (unrelease). | `attempt_result.released_at`, `POST /results/<attempt_id>/release`, `/unrelease` in `app/results.py` |
| Result | An attempt's total, percentage and pass/fail, derived from question scores (override if present, else automatic). | `attempt_totals`, `summarize` in `app/scoring.py` |
| Resend | Sending the same invite link again to the candidate. | `invite_resend` in `app/invites.py` |
| Review (candidate) | Page where the candidate checks their answers before submitting. | `GET /exam/<token>/submit` in `app/exam.py` |
| Review (examiner) | Page where an examiner inspects an attempt's answers and scores. | `GET /results/<attempt_id>` in `app/results.py` |
| Revoke | Withdrawing an invite so its link no longer works. | `invite_revoke` in `app/invites.py`, status `revoked` |
| Server-side session | Login session stored in the database and expiring after 8 hours. | table `auth_session`, `SESSION_MAX_AGE` in `app/auth.py` |
| Set-password link | Time-limited (48 hours) link by which a new examiner sets a password; a new link invalidates the previous one. | table `set_password_link`, `LINK_VALID_FOR` in `app/accounts.py` |
| Spec | Numbered feature specification 001..008. | `docs/specs/` |
| Story map | Product backlog of user stories. | `docs/product/story-map.md` |
| Submit | The candidate's final hand-in of an attempt; triggers scoring. | `POST /exam/<token>/submit` in `app/exam.py`, `score_attempt` |
| TCRR | IWF Technical Competition Rules and Regulations, the subject of the exam. | `docs/product/story-map.md` |
| Token | Random secret in an invite link (stored readable so it can be resent) or set-password link (stored hashed). | `new_token`, `hash_token` in `app/security.py` |
| True/false | Question kind (`true-false`) stored as a multiple-choice question with fixed options "True" and "False". | `TRUE_FALSE`, `TRUE_FALSE_OPTIONS` in `app/qbank.py`, spec 008 |
