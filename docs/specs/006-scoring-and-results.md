# Feature Specification: Scoring, Review and Results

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
| Feature ID      | 006                                                      |
| Stories         | 012, 013, 014, 015, 016, 017                             |
| Status          | Draft                                                    |
| Author          | peterprinsen                                             |
| Created         | 2026-11-30                                               |
| Last updated    | 2026-11-30                                               |
| Epic / Parent   | Review scores (docs/product/story-map.md)                |
| Arc42 reference | None yet (docs/architecture is still an empty template)  |

### 1.1 Problem Statement

Once candidates have submitted the TCRR exam (spec 005), someone has to score it, correct unfair outcomes, keep an overview of everyone's results and tell candidates whether they passed. Doing this by hand is slow and error-prone.

### 1.2 Goal

Submitted exams are scored automatically (multiple-choice, true/false and open number-series questions). The examiner can review every attempt, override individual question scores with a note, see all candidates' results in one overview, and release the result to the candidate. A candidate passes with a total of at least 80%.

### 1.3 Non-Goals

- Manual grading of free-text answers (the only open question type is the number series)
- A configurable pass mark; it is fixed at 80% and cannot be set or changed
- Overriding the pass/fail outcome directly; it always follows from the scores
- Showing the candidate per-question detail or correct answers
- Certificates or emailing results to candidates
- Statistics per question (e.g. most-missed questions)
- Taking the exam (spec 005) and inviting candidates (spec 004)

## 2. User Stories

### US-012: Automatic grading of multiple-choice and true/false answers

**As an** examiner,
**I want** multiple-choice and true/false answers to be graded automatically,
**so that** I do not have to mark them by hand.

### US-013: Automatic scoring of open answers

**As an** examiner,
**I want** open number-series answers to be scored automatically against the correct series,
**so that** scoring is fast and consistent.

### US-014: Override scores

**As an** examiner,
**I want** to override any score and add a note,
**so that** I can correct unfair outcomes and leave a record of why.

### US-015: Overview of all scores

**As an** examiner,
**I want** an overview of all candidates' scores, with filter, sort and CSV export,
**so that** I keep an overview of everyone's results in one place.

### US-016: Pass mark

**As an** examiner,
**I want** to see whether a candidate passed, with the pass mark fixed at 80%,
**so that** every candidate is judged by the same standard.

### US-017: Candidate sees result

**As a** candidate,
**I want** to see my final result once the examiner has released it,
**so that** I know whether I passed.

## 3. Functional Requirements

| ID     | Requirement                                                                                                                                              | Priority | User Story     |
| ------ | -------------------------------------------------------------------------------------------------------------------------------------------------------- | -------- | -------------- |
| FR-001 | The system shall score each multiple-choice and true/false answer automatically on submit: 1 point if the selected option is correct, otherwise 0 (a blank answer scores 0). | Must | US-012         |
| FR-002 | The system shall score each open answer automatically on submit as 4 points minus 1 point per error (wrong, missing or extra entry; order ignored; never below 0), as defined in spec 002. | Must | US-013 |
| FR-003 | The system shall score each answer against the question version the candidate was given (specs 003 and 005).                                              | Must     | US-012, US-013 |
| FR-004 | The system shall calculate the exam total as the sum of the question scores, the maximum possible total, and the percentage (total / maximum).             | Must     | US-012, US-013 |
| FR-005 | The system shall let the examiner open a submitted attempt and see, per question, the candidate's answer, the correct answer and the automatic score.     | Must     | US-014         |
| FR-006 | The system shall let the examiner override the score of any question with a whole number from 0 up to that question's maximum, requiring a note; the automatic score stays visible. | Must | US-014 |
| FR-007 | The system shall use a fixed pass mark of 80% that cannot be set or changed.                                                                              | Must     | US-016         |
| FR-008 | The system shall mark an attempt as passed when its total is at least 80% of the maximum, using the scores after overrides, and as failed otherwise.      | Must     | US-016         |
| FR-009 | The system shall show the examiner an overview of all candidates with name, email, status, total, percentage, pass/fail and whether the result is released. | Must   | US-015         |
| FR-010 | The system shall let the examiner filter the overview (by status, pass/fail and released) and sort it by each column.                                     | Should   | US-015         |
| FR-011 | The system shall let the examiner export the overview, as currently filtered and sorted, to CSV.                                                          | Should   | US-015         |
| FR-012 | The system shall let the examiner release the result of a submitted attempt; until then the candidate sees no result.                                     | Must     | US-017         |
| FR-013 | The system shall show a candidate whose result is released the total, the maximum, the percentage and pass/fail when they open their link, and no per-question detail or correct answers. | Must | US-017 |
| FR-014 | The system shall let the examiner withdraw a release, returning the attempt to "ready for review".                                                        | Should   | US-017         |
| FR-015 | The system shall make review, overriding, the overview, export and releasing available to examiners only.                                                 | Must     | US-014, US-015, US-017 |

## 4. Acceptance Scenarios

### SC-001: Multiple-choice scoring (FR-001)

```gherkin
Given a candidate submitted an exam with 3 multiple-choice questions
  And they answered 2 correctly, 1 incorrectly
When the exam is submitted
Then the multiple-choice questions score 1, 1 and 0
```

### SC-002: Blank multiple-choice answer (FR-001)

```gherkin
Given a candidate left a multiple-choice question blank
When the exam is submitted
Then that question scores 0
```

### SC-003: Open question scoring (FR-002)

```gherkin
Given an open question (worth 4 points) with the correct series "60, 65, 70"
When a candidate answers "60, 70, 75"
Then the score is 2 (65 is missing, 75 is extra: 2 errors)
```

### SC-004: Open score floor and order (FR-002)

```gherkin
Given an open question (worth 4 points) with the correct series "60, 65"
When a candidate answers "1, 2, 3, 4"
Then the score is 0
When a candidate answers "65, 60"
Then the score is 4
```

### SC-005: Scored against the given version (FR-003)

```gherkin
Given a candidate was given version 1 of a question
  And an examiner later changes the correct option (version 2)
When the candidate's exam is scored
Then the answer is scored against version 1
```

### SC-006: Total and percentage (FR-004)

```gherkin
Given an exam with a maximum possible total of 50
When a candidate's question scores add up to 41
Then the total is 41 of 50
  And the percentage is 82%
```

### SC-007: Review an attempt (FR-005)

```gherkin
Given I am logged in as an examiner
When I open a submitted attempt
Then for each question I see the candidate's answer, the correct answer and the automatic score
```

### SC-008: Override with a note (FR-006)

```gherkin
Given I am reviewing an attempt
When I change the score of question 7 from 0 to 1 and enter the note "Ambiguous wording"
Then the question score is 1
  And the automatic score 0 and my note remain visible
  And the total and percentage are recalculated
```

### SC-009: Override without a note or out of range (FR-006)

```gherkin
Given I am reviewing an attempt
When I override a question score without a note, or with a score above the question's maximum
Then the override is not saved
  And I am told what is wrong
```

### SC-010: Pass mark is fixed (FR-007)

```gherkin
Given I am logged in as an examiner
Then there is no way to set or change the pass mark
  And the pass mark shown is 80%
```

### SC-011: Pass and fail (FR-008)

```gherkin
Given an exam with a maximum total of 50
Then an attempt with total 40 (80%) has passed
  And an attempt with total 39 (78%) has failed
```

### SC-012: Override changes the outcome (FR-008)

```gherkin
Given an attempt with total 39 of 50 (failed)
When I override a question score so that the total becomes 40
Then the attempt shows as passed
```

### SC-013: Overview (FR-009)

```gherkin
Given 3 candidates were invited and 2 submitted
When I open the overview
Then I see all 3 candidates with name, email and status
  And for the 2 submitted ones the total, percentage, pass/fail and released yes/no
  And the candidate who has not submitted shows no score
```

### SC-014: Filter and sort (FR-010)

```gherkin
Given the overview contains passed and failed candidates
When I filter on "failed" and sort by percentage ascending
Then I see only failed candidates, lowest percentage first
```

### SC-015: CSV export (FR-011)

```gherkin
Given I have filtered the overview on "passed"
When I export to CSV
Then the file contains the same columns and only the rows I see
```

### SC-016: Release a result (FR-012)

```gherkin
Given a submitted attempt that is not released
When the candidate opens their link
Then they see only that the exam was submitted
When I release the result
Then the overview shows released "yes"
```

### SC-017: Candidate sees released result (FR-013)

```gherkin
Given my result has been released with total 41 of 50
When I open my link
Then I see "41 of 50", "82%" and "Passed"
  And I see no per-question detail and no correct answers
```

### SC-018: Withdraw a release (FR-014)

```gherkin
Given a released result
When I withdraw the release
Then the candidate no longer sees the result
  And the attempt is "ready for review" again
```

### SC-019: Candidate cannot review (FR-015)

```gherkin
Given I am logged in as a candidate
When I try to open the overview, an attempt review, or the export
Then I am denied access
```

## 5. Domain Model

### 5.1 Entities

#### AttemptResult

The result of one submitted ExamAttempt (spec 005).

| Attribute     | Type     | Constraints                                   | Description                                       |
| ------------- | -------- | --------------------------------------------- | ------------------------------------------------- |
| id            | UUID     | PK, generated                                 |                                                   |
| attemptId     | UUID     | required, unique, references ExamAttempt      | One result per submitted attempt                  |
| total         | integer  | derived, 0..maxTotal                          | Sum of the final question scores                  |
| maxTotal      | integer  | derived, > 0                                  | Sum of the question maximums                      |
| percentage    | decimal  | derived, 0..100                               | total / maxTotal                                  |
| passed        | boolean  | derived                                       | True when total * 100 >= 80 * maxTotal            |
| releasedAt    | datetime | optional                                      | Set when released; cleared when the release is withdrawn |
| releasedBy    | UUID     | optional, references an examiner              |                                                   |

#### QuestionScore

The score of one answered question in an attempt.

| Attribute         | Type     | Constraints                                   | Description                                    |
| ----------------- | -------- | --------------------------------------------- | ---------------------------------------------- |
| id                | UUID     | PK, generated                                 |                                                |
| attemptQuestionId | UUID     | required, unique, references AttemptQuestion  | One score per question in the attempt          |
| maxScore          | integer  | required, >= 1                                | 1 for multiple-choice and true/false; 4 for open |
| automaticScore    | integer  | required, 0..maxScore, immutable              | Calculated on submit                           |
| overrideScore     | integer  | optional, 0..maxScore                         | Set by an examiner                             |
| overrideNote      | string   | required when overrideScore is set, max 1000 chars | Reason for the override                  |
| overriddenBy      | UUID     | optional, references an examiner              |                                                |
| overriddenAt      | datetime | optional                                      |                                                |

The **final score** of a question is `overrideScore` if present, otherwise `automaticScore`.

### 5.2 Relationships

- A submitted **ExamAttempt** has exactly one **AttemptResult**
- An **AttemptResult** is the sum of the **QuestionScores** of its attempt (one per AttemptQuestion)
- A **QuestionScore** belongs to exactly one AttemptQuestion and is scored against the question version of that AttemptQuestion

### 5.4 Domain Rules and Invariants

- **Fixed pass mark**: The pass mark is 80% and is not stored as a setting.
- **Pass rule**: `passed` is true if and only if `total * 100 >= 80 * maxTotal`; no rounding before comparing.
- **Automatic score is immutable**: Overriding never changes the automatic score.
- **Override needs a note**: An override score is only valid together with a note.
- **Score range**: A final question score is always between 0 and the question's maximum.
- **Fixed weights**: A multiple-choice or true/false question has a maximum score of 1; an open question has a maximum score of 4.
- **Derived totals**: total, maxTotal, percentage and passed always follow from the final question scores.
- **Only submitted attempts are scored**: Attempts that are not submitted have no result.
- **No release without a result**: Only a submitted attempt can be released.

## 6. Non-Functional Requirements

| ID      | Category     | Requirement                                                                                                   |
| ------- | ------------ | ------------------------------------------------------------------------------------------------------------- |
| NFR-001 | Performance  | Automatic scoring of a 40-question attempt completes within 2 seconds of submit.                              |
| NFR-002 | Performance  | The overview loads in under 2 seconds at p95 for 500 candidates.                                              |
| NFR-003 | Security     | Only authenticated examiners may see other candidates' scores, review, override, release or export.           |
| NFR-004 | Security     | A candidate can only see their own released result, via their own link.                                       |
| NFR-005 | Privacy      | The CSV export contains only the overview columns and is generated on request, not stored or emailed.         |
| NFR-006 | Auditability | Every override records who made it, when, and the note; it cannot be removed silently.                        |

## 7. Edge Cases and Error Scenarios

| ID   | Scenario                                                               | Expected Behavior                                                                  |
| ---- | ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| EC-1 | Examiner overrides a score after the result was released               | The result is recalculated and the candidate sees the updated result; the examiner is warned first |
| EC-2 | Exam contains no questions with points (maxTotal is 0)                 | Cannot occur: an exam must have questions (spec 005 EC-6); no result is calculated otherwise |
| EC-3 | Examiner removes an override                                           | The question returns to its automatic score; the total is recalculated; the removal is recorded |
| EC-4 | Two examiners override the same question simultaneously                | The second save is rejected with a message that the score changed                  |
| EC-5 | Examiner double-clicks Release                                         | Released once                                                                      |
| EC-6 | CSV field starts with =, +, - or @ (e.g. a name)                       | The value is neutralized so a spreadsheet does not run it as a formula             |
| EC-7 | Candidate who is not submitted or not released opens their link        | Sees "in progress" or "submitted, result follows later" respectively; no scores    |
| EC-8 | Name or email contains commas, quotes or line breaks                   | The CSV is still valid (fields correctly quoted)                                   |
| EC-9 | A question the candidate answered was deleted in the question bank      | Scoring and review still work, using the stored version (spec 003)                 |
| EC-10| Overview has no candidates                                             | Shows an empty state, not an error; export gives a CSV with only headers           |
| EC-12| Open question left unanswered | Scores 0 points. (Applying "4 minus 1 per missing entry" to a blank answer would award points for no answer; decided during implementation, see open question 3.) |
| EC-11| Revoked invite with partial answers (spec 004)                         | Appears in the overview with status "revoked" and no score; not scored             |

## 8. Success Criteria

| ID      | Criterion                                                                                    |
| ------- | -------------------------------------------------------------------------------------------- |
| SUC-001 | All acceptance scenarios (SC-001 to SC-019) pass.                                            |
| SUC-002 | Every submitted exam is scored without examiner action; no manual marking is needed.        |
| SUC-003 | An examiner can find any candidate's result and release it in under 1 minute.               |
| SUC-004 | No candidate can see a result before it is released.                                         |

## 9. Dependencies and Constraints

### 9.1 Dependencies

- Spec 005 (submitted attempts, AttemptQuestion with question versions)
- Spec 002 (scoring rule and maximum score of open questions)
- Specs 003 and 004 (question versions; invite status and links)
- Examiner login / role-based access (spec 007)

### 9.2 Constraints

- The pass mark is fixed at 80% and cannot be changed (decided with the product owner).
- Results are released manually by the examiner; the candidate sees only the total, percentage and pass/fail.
- The whole application is in English, including all screens, messages and the CSV headers.

### 9.3 Architecture References

| Arc42 Section          | Relevance to This Feature                                               |
| ---------------------- | ----------------------------------------------------------------------- |
| All                    | docs/architecture is still an empty template; nothing to reference yet |

## 10. Open Questions

| #   | Question                                                                                                              | Owner | Status | Resolution |
| --- | --------------------------------------------------------------------------------------------------------------------- | ----- | ------ | ---------- |
| 1   | Which spec covers examiner login and roles (FR-015)?                                                                  | Peter | Closed | Spec 007 (examiner login and accounts). |
| 2   | Should a multiple-choice question always be worth 1 point, or may open questions weigh more by design? | Peter | Closed | Multiple-choice is worth 1 point, open questions 4 points; both fixed (confirmed 2026-11-30). |
| 3   | Is it right that an unanswered open question scores 0 instead of 4 minus the number of missing entries? (Implemented as 0.) | Peter | Open   |            |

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
