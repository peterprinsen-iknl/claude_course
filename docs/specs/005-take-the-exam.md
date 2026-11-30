# Feature Specification: Take the Exam

<!--
  TEMPLATE INSTRUCTIONS
  =====================
  Fill in each section focusing on WHAT the feature does and WHY - not HOW it should
  be implemented.

  Usage:
  - One spec per feature or functional slice; a spec may cover one or more stories
  - Feature ID: the next free spec number in docs/specs/, independent of story numbers
  - Store in docs/specs/ and version-control alongside your code
  - Use [NEEDS CLARIFICATION: question] markers for unresolved decisions (max 3)
  - Remove optional sections that don't apply - don't leave them as N/A
  - Reference your arc42 architecture docs where relevant rather than duplicating them
-->

## 1. Overview

| Field           | Value                                                    |
| --------------- | -------------------------------------------------------- |
| Feature ID      | 005                                                      |
| Stories         | 008, 009, 010, 011                                       |
| Status          | Implemented                                                    |
| Author          | peterprinsen                                             |
| Created         | 2026-11-30                                               |
| Last updated    | 2026-11-30                                               |
| Epic / Parent   | Take the exam (docs/product/story-map.md)                |
| Arc42 reference | None yet (docs/architecture is still an empty template)  |

### 1.1 Problem Statement

New referees of the Nederlandse Gewichthefbond need to be examined remotely on the IWF TCRR. A candidate who received an invite (spec 004) needs a reliable way to open the exam, answer all questions at their own pace, not lose work when the connection drops, and hand in the result.

### 1.2 Goal

A candidate opens their link, reads the instructions, starts the exam, answers multiple-choice, true/false and open (number series) questions without a time limit, has every answer saved automatically, can resume later, and submits the exam with a confirmation.

### 1.3 Non-Goals

- A time limit or countdown timer (removed from story 009)
- Inviting and revoking candidates (spec 004)
- Grading, scores and overriding scores (stories 012-016)
- Showing results or correct answers to the candidate (story 017)
- Random subsets of questions; every candidate gets all questions
- Supervision or anti-cheating measures (proctoring, tab detection)
- Multiple attempts
- Reopening a submitted exam

## 2. User Stories

### US-008: Open the link and read the instructions

**As a** candidate,
**I want** to open my link and read the exam instructions before starting,
**so that** I know what to expect.

### US-009: Answer questions

**As a** candidate,
**I want** to answer multiple-choice, true/false and open questions without a time limit,
**so that** I can answer carefully.

### US-010: Autosave and resume

**As a** candidate,
**I want** my answers to be saved automatically,
**so that** I can resume after losing connection.

### US-011: Submit the exam

**As a** candidate,
**I want** to submit my exam and see a confirmation,
**so that** I know it was received.

## 3. Functional Requirements

| ID     | Requirement                                                                                                                                                  | Priority | User Story |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------- | ---------- |
| FR-001 | The system shall show a candidate who opens a valid link a welcome page with their name and the instructions (how it works, one attempt, no time limit, number of questions). | Must | US-008 |
| FR-002 | The system shall start the exam only when the candidate clicks "Start exam", and set the invite status to started.                                           | Must     | US-008     |
| FR-003 | The system shall give the candidate all current questions in a random order per candidate, with the 3 options of each multiple-choice question also shuffled (a true/false question always shows True before False); the order stays the same when the candidate returns. | Must | US-009 |
| FR-004 | The system shall let the candidate select exactly one of the options of a multiple-choice question (3 options) or a true/false question (True or False) and change that choice.                                 | Must     | US-009     |
| FR-005 | The system shall let the candidate enter a series of entries (whole numbers with an optional "+", e.g. 60, 65, 70+) for an open question, and flag invalid input immediately. | Must | US-009 |
| FR-006 | The system shall not impose a time limit on the exam.                                                                                                        | Must     | US-009     |
| FR-007 | The system shall let the candidate move freely between questions, see which questions are unanswered, and leave questions blank.                             | Must     | US-009     |
| FR-008 | The system shall save each answer automatically when it is given or changed.                                                                                 | Must     | US-010     |
| FR-009 | The system shall warn the candidate when the connection is lost, keep their input, and save unsaved answers when the connection returns.                     | Must     | US-010     |
| FR-010 | The system shall resume at the saved state, with the same question order, when the candidate reopens the same link later, also on another device.            | Must     | US-010     |
| FR-011 | The system shall let the candidate submit via a button with a confirmation prompt that warns about unanswered questions.                                     | Must     | US-011     |
| FR-012 | The system shall show a confirmation after submitting (submitted, results follow later) and no longer allow answers to be changed.                           | Must     | US-011     |
| FR-013 | The system shall not show the candidate correct answers or scores during the exam or on the submit confirmation.                                             | Must     | US-009, US-011 |
| FR-014 | The system shall show a progress indicator, e.g. "12 of 40 answered".                                                                                        | Should   | US-009     |
| FR-015 | The system shall deny access, as defined in spec 004, to revoked or unknown links.                                                                           | Must     | US-008     |

## 4. Acceptance Scenarios

### SC-001: Welcome page (FR-001, FR-002)

```gherkin
Given I have an active invite as "Jan de Vries"
When I open my link
Then I see a welcome page with my name and the instructions
  And the exam has not started yet
```

### SC-002: Start the exam (FR-002)

```gherkin
Given I am on the welcome page
When I click "Start exam"
Then I see the first question
  And my invite status is "started"
```

### SC-003: Shuffled order, stable on return (FR-003)

```gherkin
Given two candidates start the exam
Then they receive the same questions
  And the question order and the order of the options can differ between them
When the first candidate reloads the page
Then their order is unchanged
```

### SC-004: Answer a multiple-choice question (FR-004)

```gherkin
Given I am on a multiple-choice question
When I select option 2 and later select option 3
Then only option 3 is selected
```

### SC-005: Answer an open question (FR-005)

```gherkin
Given I am on an open question
When I enter "60, 65, 70+"
Then my answer is accepted as 3 entries
```

### SC-006: Invalid open answer flagged (FR-005)

```gherkin
Given I am on an open question
When I enter "60, abc"
Then "abc" is flagged as invalid immediately
```

### SC-007: No time limit (FR-006)

```gherkin
Given I started the exam 3 days ago and have not submitted
When I open my link
Then I can continue answering
```

### SC-008: Free navigation (FR-007)

```gherkin
Given I answered question 1 and skipped question 2
When I go to question 3 and then back to question 1
Then my answer to question 1 is still there
  And question 2 is shown as unanswered
```

### SC-009: Autosave (FR-008)

```gherkin
Given I answer a question
When I close the browser without submitting
Then my answer is stored
```

### SC-010: Connection lost (FR-009)

```gherkin
Given I am answering and my connection drops
When I answer another question
Then I see a warning that my connection was lost
  And my input stays on screen
When the connection returns
Then the answer is saved without further action
```

### SC-011: Resume on another device (FR-010)

```gherkin
Given I answered 10 questions on my laptop
When I open the same link on my phone
Then I see my 10 answers
  And the questions are in the same order
```

### SC-012: Submit with unanswered questions (FR-011)

```gherkin
Given I left 3 questions unanswered
When I click "Submit"
Then I am warned that 3 questions are unanswered
  And I can go back or confirm the submission
```

### SC-013: Submit confirmation (FR-012, FR-013)

```gherkin
Given I confirm the submission
Then I see a confirmation that my exam was submitted
  And I see no scores or correct answers
  And my invite status is "submitted"
When I open my link again
Then I cannot change my answers
```

### SC-014: Progress indicator (FR-014)

```gherkin
Given the exam has 40 questions and I answered 12
Then I see "12 of 40 answered"
```

### SC-015: Revoked or unknown link (FR-015)

```gherkin
Given my invite has been revoked
When I open my link
Then I see that access was withdrawn
  And I cannot start or continue the exam
```

## 5. Domain Model

### 5.1 Entities

#### ExamAttempt

The single attempt belonging to an invite (spec 004).

| Attribute   | Type     | Constraints                                  | Description                                  |
| ----------- | -------- | -------------------------------------------- | -------------------------------------------- |
| id          | UUID     | PK, generated                                |                                              |
| inviteId    | UUID     | required, unique, references Invite         | At most one attempt per invite               |
| startedAt   | datetime | required, immutable                          | Set when the candidate clicks "Start exam"   |
| submittedAt | datetime | optional                                     | Set on submit; attempt is then read-only     |

#### AttemptQuestion

A question as it was presented to this candidate.

| Attribute       | Type    | Constraints                            | Description                                         |
| --------------- | ------- | -------------------------------------- | --------------------------------------------------- |
| id              | UUID    | PK, generated                          |                                                     |
| attemptId       | UUID    | required, references ExamAttempt       |                                                     |
| questionId      | UUID    | required, references Question          |                                                     |
| questionVersion | integer | required, immutable                    | Version of the question when the exam started (spec 003) |
| position        | integer | required, unique per attempt           | Random order, fixed at start                        |
| optionOrder     | list    | required for multiple-choice           | Shuffled order of the 3 options, fixed at start     |

#### Answer

| Attribute         | Type     | Constraints                                        | Description                                   |
| ----------------- | -------- | -------------------------------------------------- | --------------------------------------------- |
| id                | UUID     | PK, generated                                      |                                               |
| attemptQuestionId | UUID     | required, unique, references AttemptQuestion       | One answer per question                       |
| selectedOptionId  | UUID     | multiple-choice only, optional                     | Chosen option                                 |
| entries           | list     | open questions only, optional                      | Entered entries (whole number + optional "+") |
| updatedAt         | datetime | generated                                          | Last save                                     |

### 5.2 Relationships

- An **Invite** has at most one **ExamAttempt**
- An **ExamAttempt** has one **AttemptQuestion** per question in the exam
- An **AttemptQuestion** has at most one **Answer** (none when left blank)

### 5.4 Domain Rules and Invariants

- **One attempt**: An invite has at most one ExamAttempt.
- **Fixed exam**: The set of questions, their versions, their order and the option order are fixed when the exam starts and never change afterwards, even if the question bank changes (spec 003).
- **Read-only after submit**: Answers can never be created or changed once `submittedAt` is set.
- **One choice**: A multiple-choice answer refers to exactly one of the 3 options of that question.
- **Valid entries**: Entries of an open answer are whole numbers with an optional "+".
- **Status coupling**: Invite status is "started" once the attempt exists and "submitted" once `submittedAt` is set.

## 6. Non-Functional Requirements

| ID      | Category     | Requirement                                                                                                   |
| ------- | ------------ | ------------------------------------------------------------------------------------------------------------- |
| NFR-001 | Performance  | An answer is saved within 1 second at p95 under normal connection conditions.                                 |
| NFR-002 | Reliability  | No answer is lost when the connection drops; at most the last unsaved change is retried on reconnect.         |
| NFR-003 | Security     | A candidate can only see and change the attempt that belongs to their own link.                               |
| NFR-004 | Security     | Correct answers are never sent to the candidate's device during the exam.                                     |
| NFR-005 | Usability    | The exam is usable on a phone screen as well as on a desktop.                                                 |
| NFR-006 | Scalability  | At least 50 candidates can take the exam at the same time without degradation.                                |

## 7. Edge Cases and Error Scenarios

| ID   | Scenario                                                        | Expected Behavior                                                                  |
| ---- | --------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| EC-1 | Candidate opens the link on two devices at the same time        | Last saved answer wins per question; no duplicate attempt is created               |
| EC-2 | Candidate double-clicks "Start exam" or "Submit"                | Applied once; one attempt, one submission                                          |
| EC-3 | Examiner edits or deletes a question during the attempt         | The candidate keeps seeing the version from the start of the exam (spec 003)       |
| EC-4 | Invite is revoked while the candidate is answering              | The next save is refused; the candidate sees the "access withdrawn" message; answers so far are kept (spec 004) |
| EC-5 | Connection drops during submit                                  | Candidate is told the submit did not complete and can retry; no half-submitted state |
| EC-6 | Question bank is empty when the candidate clicks "Start exam"   | The exam does not start; the candidate sees a message to contact the examiner      |
| EC-7 | Open answer is left empty or contains duplicate entries         | Empty means unanswered; duplicate entries are flagged as invalid                   |
| EC-8 | Candidate uses the browser back button or refreshes             | The exam state is restored from the saved answers                                  |
| EC-9 | Candidate tries to open the link after submitting               | Sees the submitted confirmation; cannot change anything                            |

## 8. Success Criteria

| ID      | Criterion                                                                                   |
| ------- | ------------------------------------------------------------------------------------------- |
| SUC-001 | All acceptance scenarios (SC-001 to SC-015) pass.                                           |
| SUC-002 | A candidate can complete a 40-question exam without losing any answer, including one connection drop. |
| SUC-003 | No candidate can see correct answers or scores before the examiner releases results.        |

## 9. Dependencies and Constraints

### 9.1 Dependencies

- Spec 004 (invites, links, status, revocation)
- Specs 001, 002 and 003 (question types and question versions)
- Grading of the submitted attempt (stories 012-016)
- Examiner login / role-based access, for question bank and invite management (spec 007)

### 9.2 Constraints

- No time limit; all questions are given, in shuffled order (decided with the product owner).
- The exam must be takeable remotely, without an account.
- One attempt per invite; a submitted exam is final and cannot be reopened.
- The whole application is in English: questions, welcome page, instructions and messages (matching the IWF TCRR).

### 9.3 Architecture References

| Arc42 Section          | Relevance to This Feature                                               |
| ---------------------- | ----------------------------------------------------------------------- |
| All                    | docs/architecture is still an empty template; nothing to reference yet |

## 10. Open Questions

| #   | Question                                                                                                                | Owner | Status | Resolution |
| --- | ----------------------------------------------------------------------------------------------------------------------- | ----- | ------ | ---------- |
| 1   | Should a submitted exam be re-openable by the examiner (e.g. after a technical problem)?                                | Peter | Closed | No; a submitted exam cannot be reopened (confirmed 2026-11-30). |
| 2   | Which languages must the exam and instructions support (Dutch only, or also English, as the TCRR is in English)?        | Peter | Closed | Everything is in English: questions, welcome page, instructions and messages (confirmed 2026-11-30). |

---

<!--
  CHECKLIST
  =========
  - [ ] Problem statement is clear and concise
  - [ ] Every US-NNN matches a story map number listed in the Stories row
  - [ ] All user stories have acceptance scenarios
  - [ ] Each functional requirement traces to a user story
  - [ ] Domain model covers all entities mentioned in the requirements
  - [ ] Domain rules and invariants are listed
  - [ ] Edge cases cover failure modes, not just happy paths
  - [ ] Non-functional requirements are specific and measurable
  - [ ] Arc42 references point to the right sections
  - [ ] No more than 3 [NEEDS CLARIFICATION] markers remain
  - [ ] Open questions are assigned and have a resolution path
-->
