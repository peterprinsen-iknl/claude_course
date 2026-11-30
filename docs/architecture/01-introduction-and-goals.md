# 1. Introduction and Goals

## Requirements Overview

"TCRR referee exam" is a remote online exam for new referees of the Nederlandse Gewichthefbond on the IWF TCRR (Technical Competition Rules and Regulations). The goal is to examine candidates consistently, anywhere, anytime (`docs/product/story-map.md`). Examiners and administrators (an administrator is an examiner with extra rights) manage questions, invites and results. Candidates take the exam through a personal invite link and have no account.

Capabilities by story-map activity (story numbers from `docs/product/story-map.md`, specs in `docs/specs/`):

| Activity | Stories | Capability | Spec |
| -------- | ------- | ---------- | ---- |
| Manage examiner access | 018, 019 | Examiner logs in and out with email and password; administrator adds and removes examiners (set-password links by email) | 007 |
| Manage the question bank | 001, 002, 020, 003 | Add multiple-choice, open number-series and true/false questions; edit and delete them (versioned, answered questions keep their old version) | 001, 002, 008, 003 |
| Manage candidate access | 005, 007 | Invite a candidate by email with a unique exam link; resend; revoke | 004 |
| Take the exam | 008, 009, 010, 011 | Open link, read instructions, answer all three question types without a time limit, autosave and resume, submit with confirmation | 005 |
| Review scores | 012, 013, 014, 015, 016, 017, 021, 022 | Automatic scoring of multiple-choice, true/false and number-series answers; override with a note; overview with filter, sort and CSV export; pass at 80% (`PASS_PERCENT` in `app/scoring.py`); candidate sees the result once the examiner releases it; on the review page every question is light green (full marks) or light red (anything less) | 006, 009, 010 |

Also in the repository: the 101 IWF 2026 questions ship as the default question bank (`app/data/default_questions.json`, loaded once by `app/seed.py`), and `flask import-questions` imports IWF exam PDFs (`app/importer.py`). These are not separate stories in the story map.

## Quality Goals

Derived from the NFR sections (section 6) of specs 001-008 and from the implemented design.

| Priority | Quality Goal | Motivation |
| -------- | ------------ | ---------- |
| 1 | Security and access control | Exam content and results must not leak or be changed by outsiders. Specs require unguessable links (at least 128 bits, spec 004 NFR-001), immediate effect of revocation and examiner removal (004 NFR-003, 007 NFR-004), examiner-only management (001-008), no correct answers sent to the candidate's device (005 NFR-004, 008 NFR-003), escaped user text (001 NFR-003), and salted slow password hashes (007 NFR-001). Code: `app/security.py`, `app/auth.py`, session cookie settings in `app/__init__.py`. |
| 2 | Reliability and data integrity | A candidate must not lose answers when the connection drops (005 NFR-002, autosave and resume). Edits and deletes apply completely or not at all (003 NFR-003). Past answers and scores stay correct after a question changes (versioned storage in `app/qbank.py`, tables `question_version`, `attempt_question`, `question_score`). Database writes go through `transaction()` in `app/db.py`. |
| 3 | Fairness and correctness of scoring | Candidates must be examined consistently. Scoring is deterministic and the pass mark is fixed at 80% and deliberately not configurable (`app/scoring.py`, `app/series.py`, spec 006). |
| 4 | Auditability and privacy | Overrides record who, when and the note and cannot be removed silently (006 NFR-006). Candidate and examiner personal data is visible only to the permitted roles (004 NFR-005, 007 NFR-007, 006 NFR-005). |
| 5 | Usability and simplicity | Candidates need no account and no time limit, and the exam works on a phone and a desktop (005 NFR-005). Operation stays simple: server-rendered Jinja pages, SQLite file, no ORM. The spec performance targets (for example 1 second p95 to save, 2 seconds for overview with 500 candidates, 50 simultaneous candidates in 005 NFR-006) are modest. |

The priority order is the author's reading of the specs; the specs themselves do not rank the NFRs. No load or performance tests exist in the repository, so the performance targets are not verified.

## Stakeholders

| Role/Name | Expectations |
| --------- | ------------ |
| Candidate (new referee) | Simple access through a personal link without an account; no time limit; no lost answers; clear confirmation on submit; sees the final result only after release |
| Examiner | Maintains the question bank; invites, resends and revokes; reviews and overrides scores with a note; overview with filter, sort and CSV export |
| Administrator (examiner with extra rights) | Everything an examiner does, plus adding and removing examiner accounts; the first administrator is created with `flask --app app create-admin` |
| Nederlandse Gewichthefbond (federation) | Consistent, fair examination on the IWF TCRR with a fixed 80% pass mark |
| Developer / maintainer | Small, readable Flask code base, specs and tests per story (`tests/`), no external services other than optional SMTP |
