# 10. Quality Requirements

Source: section 6 (Non-Functional Requirements) of `docs/specs/001..008`. Coverage legend: **Test** = an automated test in `tests/`; **Code** = a mechanism in `app/` without a dedicated test; **None** = no test and no dedicated mechanism found. No performance or load test exists anywhere in `tests/`.

## Quality Tree

```mermaid
flowchart LR
    Q[Quality] --> SEC[Security]
    Q --> REL[Reliability and integrity]
    Q --> PRIV[Privacy]
    Q --> AUD[Auditability]
    Q --> PERF[Performance and scalability]
    Q --> USE[Usability]
    SEC --> S1[Access control: S1, S2, S3]
    SEC --> S2[Secrets and tokens: S4, S5, S6, S7]
    SEC --> S3[Output safety: S8, S9]
    REL --> R1[R1 no lost answers]
    REL --> R2[R2 atomic edit/delete]
    PRIV --> P1[P1, P2]
    AUD --> A1[A1 overrides]
    PERF --> F1[F1 to F5]
    USE --> U1[U1 phone screen]
```

## Quality Scenarios

| ID | Quality goal | Stimulus | Response | Measure | Source | Coverage |
| -- | ------------ | -------- | -------- | ------- | ------ | -------- |
| S1 | Security | Anonymous user or candidate calls an examiner action (add/edit/delete question, invite, resend, revoke, review, override, release, export) | Refused or redirected to login | No state change | 001-003 NFR-002, 004 NFR-002, 006 NFR-003, 008 NFR-002 | Test: `test_only_examiners_can_add_open_questions`, `test_candidates_and_anonymous_users_cannot_invite_or_revoke`, `test_only_examiners_can_review_override_release_and_export`. Code: decorators in `app/auth.py`. Not found: a dedicated test for edit/delete and multiple-choice/true-false creation |
| S2 | Security | Candidate opens another candidate's link or attempts to read another's result | Only the attempt of the own token is visible | Zero foreign data | 005 NFR-003, 006 NFR-004 | Test: `test_links_are_isolated`, `test_an_option_of_another_question_is_refused`, `test_candidate_sees_nothing_until_release` |
| S3 | Security | Invite is revoked while the candidate is in the exam | Next request is refused, answers kept | Immediately (next request) | 004 NFR-003 | Test: `test_revoked_invite_cannot_answer_but_answers_are_kept`, `test_revoking_a_started_invite` |
| S3b | Security | Examiner is removed while logged in | Next request is refused | Immediately (next request) | 007 NFR-004 | Test: `test_removed_examiner_loses_access_immediately` |
| S4 | Security | Attacker guesses an exam link | Not feasible | Links of 256 bits (`security.new_token`, `secrets.token_urlsafe(32)`); spec asks for 128 bits | 004 NFR-001, 007 NFR-002 | Test: `test_links_are_unique_and_unguessable`, `test_unknown_links_get_a_generic_message`. Code: `app/security.py` |
| S5 | Security | Database or logs are leaked | No usable passwords, sessions or set-password links | Passwords hashed with `scrypt` (werkzeug, `PASSWORD_HASH_METHOD`); sessions and set-password links stored as SHA-256 | 007 NFR-001 | Test: `test_passwords_are_stored_hashed`, `test_sessions_and_links_are_stored_hashed`. Not verified: that passwords never appear in logs or emails (no test) |
| S6 | Security | Login attempts for known and unknown emails | Same response; a dummy hash check is run for unknown emails | No timing/lockout difference (5 failures in 15 min lock 15 min) | 007 NFR-005 | Test: `test_unknown_email_is_locked_like_a_known_one`, `test_lockout_after_five_failures_and_recovery`. Code: `_DUMMY_HASH` in `app/auth.py`. Response time itself is not measured |
| S7 | Security | Cross-site form post | Rejected with HTTP 400 | CSRF token on every non-GET request | not in a spec NFR | Test: `test_posts_need_a_csrf_token_when_enabled`. Code: `security.check_csrf` (other tests set `CSRF_ENABLED` False) |
| S7b | Security | Login pages requested over plain HTTP | Only served encrypted | `SESSION_COOKIE_SECURE=1` sets Secure cookies and HSTS header; enforcement is by deployment, the app itself does not redirect or refuse HTTP | 007 NFR-003 | Code: `app/__init__.py` (opt-in via environment variable). No test. Default is off, so this depends on configuration |
| S8 | Security | User text such as `<script>` in a question | Shown escaped | Jinja autoescape | 001 NFR-003, 002 NFR-003 | Test: `test_user_text_is_escaped` (multiple choice and open series), `test_invalid_input_stays_on_screen_without_script` |
| S9 | Security | Candidate inspects page source during the exam | Correct answers absent | None sent | 005 NFR-004, 008 NFR-003 | Test: `test_correct_answers_are_not_sent_to_the_browser`, `test_true_false_correct_answer_is_not_sent_to_the_candidate` |
| R1 | Reliability | Connection drops while answering | Page script keeps input, warns and retries (every 5 s and on the `online` event); answers are stored when given | At most the last unsaved change is retried | 005 NFR-002 | Test: `test_page_script_warns_retries_and_keeps_input` (checks the script text only, no browser test), `test_answers_are_stored_when_given`. Code: `app/templates/exam_question.html` |
| R2 | Integrity | Edit or delete fails halfway, or two examiners edit at once | All or nothing; second concurrent edit rejected with input kept | No partial question | 003 NFR-003 | Test: `test_concurrent_edits_the_second_is_rejected_with_input_kept`. Code: `db.transaction()`, versioned storage in `app/qbank.py`. No test that forces a mid-way failure |
| P1 | Privacy | Non-examiner requests candidate name, email or personal link | Not shown | Examiners only | 004 NFR-005 | Test: S1 tests above (examiner-only pages). Code: candidate pages show only the candidate's own name |
| P2 | Privacy | CSV export | Overview columns only, generated on request, formulas neutralised | Nothing stored or emailed | 006 NFR-005 | Test: `test_csv_export_follows_the_filter`, `test_csv_neutralizes_formulas_and_quotes_special_characters`. Not verified: "not stored or emailed" has no test |
| P3 | Privacy | Non-administrator requests examiner list | Refused | Administrators only | 007 NFR-007 | Code: `admin_required` on `app/accounts.py` routes. Not found: a test for an examiner (non-admin) being refused |
| A1 | Auditability | Examiner overrides a score | Who, when and note stored; the automatic score is kept; removal restores it | Columns `overridden_by`, `overridden_at`, `override_note` on `question_score` | 006 NFR-006 | Test: `test_override_with_note_recalculates_and_keeps_the_automatic_score`, `test_removing_an_override_restores_the_automatic_score`. Note: removing an override clears these columns (`app/results.py`), so no history of removals is kept; whether this meets "cannot be removed silently" needs confirmation |
| F1 | Performance | Save a question or edit/delete, login, save an answer | Completes in under 1 s at p95 | p95 < 1 s | 001-003, 008 NFR-001, 005 NFR-001, 007 NFR-006 | None: no measurement or test. Design is simple synchronous SQLite writes (`PRAGMA busy_timeout = 5000` in `app/db.py`) |
| F2 | Performance | Invite sent | Confirmation under 2 s at p95 | Email delivery may follow | 004 NFR-004 | None for timing. Test: `test_email_failure_keeps_the_invite_and_resend_works`. The SMTP send in `app/mail.py` runs synchronously in the request with a 10 s timeout, so a slow mail server can exceed the 2 s target |
| F3 | Performance | Submit a 40-question attempt | Scored within 2 s | < 2 s | 006 NFR-001 | None (no timing test). Scoring runs synchronously at submit in `app/scoring.py` |
| F4 | Performance | Open results overview with 500 candidates | Loads under 2 s at p95 | p95 < 2 s | 006 NFR-002 | None: no test with 500 rows |
| F5 | Scalability | 50 candidates take the exam at once | No degradation | >= 50 concurrent | 005 NFR-006 | None: no load test. One SQLite file with a 5 s busy timeout; write concurrency has not been verified |
| U1 | Usability | Exam opened on a phone | Usable | Phone and desktop | 005 NFR-005 | Code only: viewport meta tag and fluid `max-width` layout in `app/templates/base.html`. No test |
| U2 | Usability | Examiner reviews an attempt with many questions | Every question is light green ("Full marks") or light red ("Not fully correct"), with a text label | Dark text on both colours with contrast of at least 4.5:1; not colour alone | 009 NFR-001, 010 NFR-001, 010 NFR-002 | Test: `test_fully_correct_questions_are_light_green_with_a_label`, `test_wrong_and_blank_questions_are_red_with_a_label`, `test_every_question_is_either_green_or_red`. Contrast is chosen by design (`#e0f4e0` and `#fde4e4` with `#111`), not checked automatically |

## Requirements without coverage

- No test or measurement for any performance or scalability target (F1 to F5).
- U1 (phone usability) and S7b (encrypted-only login) rely on templates and deployment configuration, with no test.
- S5 (no passwords in logs or emails) and P2 ("not stored") are not tested.
- P3, and S1 for edit/delete, are not tested for the role or anonymous case.
