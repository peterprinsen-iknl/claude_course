# 11. Risks and Technical Debt

Found in the repository on 2026-11-30 (commit `5e24dd7`). `grep -rn "TODO\|FIXME" app tests` returns no hits. Probability and effort ratings are estimates, not measured.

## Risks

Ordered by priority.

| Risk | Probability | Impact | Mitigation |
| ---- | ----------- | ------ | ---------- |
| Every examiner can see and open every candidate's exam link | Certain | Low | The invite list shows the personal link of each active invite (spec 004 FR-014). An examiner who opens it and presses "Start exam" uses up that candidate's single attempt; revoking and inviting the address again gives a new attempt. Mitigation if this matters: show links only to the examiner who created the invite, or add a "preview" mode that never starts an attempt. |
| Public exam content: the default IWF 2026 questions and answer key (`app/data/default_questions.json`, 101 questions) are committed to the GitHub repository `peterprinsen-iknl/claude_course`. The repository is public (checked through the GitHub API on 2026-11-30), so the answer key is readable by candidates. | High | Candidates can look up the answers; exam validity is lost | Remove the file from the repository, or keep the repository private; load the questions through `flask import-questions` on the server instead. Not decided. |
| HTTPS only by configuration: `SESSION_COOKIE_SECURE` is `True` only when the environment variable `SESSION_COOKIE_SECURE=1` is set (`app/__init__.py`). The app has no TLS of its own, and there is no deployment automation that sets the variable. | Medium | Session cookies and invite links travel unencrypted when the variable is forgotten | Terminate TLS at a reverse proxy and set `SESSION_COOKIE_SECURE=1`; add a startup warning or a deployment checklist. |
| Mail not configured: without `MAIL_SERVER`, `app/mail.py` only logs messages and keeps them in `app.extensions["outbox"]`; invite and set-password mails are not delivered. Delivery failures raise `MailError`, which `app/invites.py` handles. | Medium | Candidates and new examiners get no link, with no visible alarm | Configure `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_USE_TLS`, `MAIL_FROM`; test one real delivery before an exam. |
| Single-writer SQLite: one file `instance/exam.sqlite`. `app/db.py` sets `busy_timeout = 5000` and `transaction()` uses `BEGIN IMMEDIATE`, so writers queue. Many candidates autosaving at once could hit the 5 s timeout. No load test exists in `tests/`. | Low to medium | Failed autosave or submit under load | Run a single server process on local disk; load-test with the expected candidate count; move to a server database only if needed. |
| No backup: the database and `instance/secret_key` live only in `instance/` (git-ignored). No backup or restore procedure exists in the repository. | Medium | Loss of questions, results and all sessions | Back up `instance/` regularly; document restore. |
| Link-only candidate identity: anyone holding the invite link can take the exam. Spec 004 open question 2 is still Open. | Medium | Impersonation or link sharing | Product owner decides; shorter invite validity or an extra check if rejected. |
| Unsupported question formats: GitHub issue #20 lists 9 IWF questions that could not be imported, so the default set (101 questions) is incomplete versus the IWF source. | Certain | Exam covers fewer questions than the IWF exam | Add the missing formats or enter the 9 questions by hand. The issue text itself was not re-read for this section. |
| Scoring rule ambiguity: spec 002 open question 2 (is "70+" against model "70" 2 errors or 1) is Open. | Low | Candidate scores may differ from examiner expectation | Product owner decides, then update `app/series.py` and spec 002 if needed. |
| In-process lockout and sessions only: login lockout (5 failures, 15 min window and duration, `app/auth.py`) and sessions (8 h) are stored in SQLite tables `login_throttle` and `auth_session`. Candidate links have no rate limiting that could be verified. | Low | Brute-force or abuse of candidate links is not throttled | Rate-limit at the reverse proxy. Not verified in code. |

## Technical Debt

| Item | Description | Effort | Priority |
| ---- | ----------- | ------ | -------- |
| Specs still "Draft" | Specs 001 to 007 have status `Draft` in their header although the code is implemented (commits "Implement spec 003/005/006"). Only spec 008 says `Implemented`. | Low | Medium |
| Open spec questions | Spec 002 question 1 (story 013 assumes manual grading while open questions are scored automatically; the story map already says automatic, so this one is effectively resolved) and question 2, and spec 004 question 2 are Open with no resolution. Spec 001 question 1 and spec 004 question 1 are closed. Other specs were only grepped for open rows in the `| Open |` format. | Low | Medium |
| Override removal loses the audit trail | Spec 006 NFR-006 says an override cannot be removed silently. `results.remove_override` clears `override_score`, `override_note`, `overridden_by` and `overridden_at`; only a flash message remains. | Medium | Low |
| Default question seeding is not atomic | `seed.seed_default_questions` calls `importer.apply_plan`, which commits one transaction per question, and writes the `app_setting` marker afterwards. A crash in between leaves a partial set; the next start fills the gap because the import skips questions that already exist. | Low | Low |
| Emails are sent inside the request | `invites.invite_new`, `invites.invite_resend` and the examiner set-password mails call `mail.send_mail` synchronously (SMTP timeout 10 s). With a slow server the 2 s target of spec 004 NFR-004 can be missed. | Low | Medium |
| No deployment automation | `.github/` holds only `agents` and `skills`; no workflows, no CI, no Dockerfile or WSGI/production server configuration was found. Tests run only by hand (`venv/Scripts/python -m pytest -q`). | Medium | Medium |
| No ORM, hand-written SQL | `app/db.py` plus `app/migrations.py` (M1 to M8, append-only, `PRAGMA user_version`). Simple, but schema changes need a new migration and care with foreign keys. | Low | Low |
| Importer depends on PDF layout | `app/importer.py` reads IWF exam PDFs with `pypdf`; a layout change breaks the import. Covered by `tests/test_import_questions.py`. | Medium | Low |
| Test naming vs specs | 10 test files for 8 specs: `test_default_questions.py` and `test_import_questions.py` have no matching spec. | Low | Low |
