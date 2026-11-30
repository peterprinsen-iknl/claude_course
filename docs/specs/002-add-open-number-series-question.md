# Feature Specification: Add Open Question (Number Series)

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
| Feature ID      | 002                                                      |
| Stories         | 002                                                      |
| Status          | Implemented                                                    |
| Author          | peterprinsen                                             |
| Created         | 2026-11-30                                               |
| Last updated    | 2026-11-30                                               |
| Epic / Parent   | Manage the question bank (docs/product/story-map.md)     |
| Arc42 reference | None yet (docs/architecture is still an empty template)  |

### 1.1 Problem Statement

The Nederlandse Gewichthefbond has no exam for new referees on the IWF TCRR. Besides multiple-choice questions (spec 001), the exam needs open questions in which a candidate enters a series of numbers (for example the weights of a sequence of attempts). Examiners need to enter the correct series so the system can check answers and score them by the number of errors.

### 1.2 Goal

An examiner can create an open question consisting of question text and a correct series of numbers. Every open question is worth a fixed 4 points. The question is stored and ready to be used in an exam, with enough information to score a candidate's answer automatically.

### 1.3 Non-Goals

- Multiple-choice questions (spec 001)
- Editing and deleting questions (story 003)
- TCRR chapter tags
- Free-text open questions graded by hand; the only open question type is the number series
- Performing the scoring itself during grading (story 012 and following); this spec only captures the data and rules needed for it
- Images or video in questions

## 2. User Stories

### US-002: Add an open question with a correct series of numbers

**As an** examiner,
**I want** to add an open question in which candidates enter a series of numbers, together with the correct series,
**so that** the system can check candidates' answers and score them by the number of errors.

## 3. Functional Requirements

An **entry** is a whole number optionally followed by a "+" (for example `60` or `70+`). `70` and `70+` are different entries.

| ID     | Requirement                                                                                                                              | Priority | User Story |
| ------ | ---------------------------------------------------------------------------------------------------------------------------------------- | -------- | ---------- |
| FR-001 | The system shall let an examiner enter question text (max 500 characters) and the correct series of 1 to 10 entries.                      | Must     | US-002     |
| FR-002 | The system shall give every open question a fixed maximum score of 4 points that the examiner cannot change.                              | Must     | US-002     |
| FR-003 | The system shall define the score of an answer as 4 points minus 1 point per error, never below 0. An error is a wrong, a missing or an extra entry. The order of entries does not matter. | Must | US-002 |
| FR-004 | The system shall reject saving when the question text is empty, the series is empty, or any entry is not a whole number with an optional "+", and show which field has the problem. | Must | US-002 |
| FR-005 | The system shall reject a series that contains the same entry twice.                                                                      | Must     | US-002     |
| FR-006 | The system shall store the saved question as an open (number series) question, available for later use in an exam.                        | Must     | US-002     |
| FR-007 | The system shall make adding questions available to examiners only, not to candidates.                                                   | Must     | US-002     |
| FR-008 | The system shall show a confirmation after saving and let the examiner add another question right away.                                  | Should   | US-002     |

## 4. Acceptance Scenarios

### SC-001: Add a valid open question (FR-001, FR-002, FR-006, FR-008)

```gherkin
Given I am logged in as an examiner
  And I am on the "add open question" page
When I enter a question text
  And I enter the correct series "60, 65, 70, 70+"
  And I save the question
Then the question is stored as an open question with the series 60, 65, 70, 70+ and a maximum score of 4
  And I see a confirmation
  And I can start adding another question
```

### SC-002: Scoring rule (FR-003)

```gherkin
Given a stored open question with the correct series "60, 65, 70"
When a candidate answers "60, 70, 75"
Then the answer contains 2 errors (65 is missing, 75 is extra)
  And the score is 2
```

### SC-003: Score never drops below 0 (FR-003)

```gherkin
Given a stored open question with the correct series "60, 65"
When a candidate answers "1, 2, 3, 4"
Then the score is 0
```

### SC-004: Order does not matter (FR-003)

```gherkin
Given a stored open question with the correct series "60, 65, 70"
When a candidate answers "70, 60, 65"
Then the answer contains 0 errors
  And the score is 4
```

### SC-005: Invalid entry is rejected (FR-004)

```gherkin
Given I am logged in as an examiner
When I enter the series "60, abc, 70" and save
Then the question is not stored
  And the series field is highlighted as invalid
```

### SC-006: Empty text or empty series is rejected (FR-004)

```gherkin
Given I am logged in as an examiner
When I leave the series empty and save
Then the question is not stored
  And the series field is highlighted as missing
```

### SC-007: Duplicate entries are rejected (FR-005)

```gherkin
Given I am logged in as an examiner
When I enter the series "60, 65, 65" and save
Then the question is not stored
  And I am told that entries must be different
```

### SC-008: "70" and "70+" are distinct (FR-005)

```gherkin
Given I am logged in as an examiner
When I enter the series "60, 70, 70+" and save
Then the question is stored with 3 entries
```

### SC-009: Candidate cannot add questions (FR-007)

```gherkin
Given I am logged in as a candidate
When I try to open the "add open question" page
Then I am denied access
  And no question can be created
```

## 5. Domain Model

### 5.1 Entities

#### Question

Shared with spec 001. This spec adds the open (number series) type.

| Attribute | Type     | Constraints                                  | Description                         |
| --------- | -------- | -------------------------------------------- | ----------------------------------- |
| id        | UUID     | PK, generated                                |                                     |
| type      | enum     | [multiple-choice, open-number-series]        | Extended here with open-number-series |
| text      | string   | required, max 500 chars, not blank           | The question as shown to candidates |
| maxScore  | integer  | open-number-series: always 4; multiple-choice: always 1 | Fixed maximum score, not editable |
| createdAt | datetime | generated, immutable                         |                                     |
| createdBy | UUID     | required, references an examiner             |                                     |

#### SeriesEntry

One entry of the correct series of an open question.

| Attribute  | Type    | Constraints                          | Description                              |
| ---------- | ------- | ------------------------------------ | ---------------------------------------- |
| id         | UUID    | PK, generated                        |                                          |
| questionId | UUID    | required, references Question        |                                          |
| number     | integer | required, whole number               | The numeric part, e.g. 70                |
| hasPlus    | boolean | required                             | True for entries like "70+"              |

### 5.2 Relationships

- An open **Question** has 1 to 10 **SeriesEntries**
- A **SeriesEntry** belongs to exactly one **Question**
- A **Question** is created by exactly one examiner

### 5.4 Domain Rules and Invariants

- **Series size**: An open question has between 1 and 10 series entries.
- **Unique entries**: Within one question, the combination of number and plus marker is unique. `70` and `70+` may both occur.
- **Fixed max score**: An open question is always worth 4 points.
- **Score range**: A score is never below 0 and never above the maximum score.
- **Errors**: Errors = wrong entries + missing entries + extra entries; each costs 1 point; order is ignored.
- **No blank text**: Question text must contain non-whitespace characters.

## 6. Non-Functional Requirements

| ID      | Category    | Requirement                                                                           |
| ------- | ----------- | ------------------------------------------------------------------------------------- |
| NFR-001 | Performance | Saving a question completes in under 1 second at p95.                                 |
| NFR-002 | Security    | Only authenticated examiners may create questions.                                    |
| NFR-003 | Security    | User-entered text is escaped when displayed so it cannot execute as markup or script. |

## 7. Edge Cases and Error Scenarios

| ID   | Scenario                                         | Expected Behavior                                                        |
| ---- | ------------------------------------------------ | ------------------------------------------------------------------------ |
| EC-1 | Question text exceeds 500 characters              | Rejected with a message naming the field and the limit                   |
| EC-2 | Series has more than 10 entries                   | Rejected with a message naming the limit                                 |
| EC-3 | Examiner double-clicks Save                       | Only one question is created                                             |
| EC-4 | Text consists only of whitespace                  | Treated as empty and rejected                                            |
| EC-5 | Entries entered with extra spaces ("60 ,  65")    | Whitespace around entries is ignored                                     |
| EC-6 | Entry contains a negative number, decimal or "++" | Rejected as invalid entry                                                |
| EC-7 | Connection is lost while saving                   | Examiner keeps their input and can retry; no partial question is stored  |

## 8. Success Criteria

| ID      | Criterion                                                            |
| ------- | -------------------------------------------------------------------- |
| SUC-001 | All acceptance scenarios (SC-001 to SC-009) pass.                    |
| SUC-002 | An examiner can add a valid open question in under 1 minute.        |

## 9. Dependencies and Constraints

### 9.1 Dependencies

- Spec 001 (Question entity and multiple-choice questions)
- Examiner login / role-based access (spec 007)

### 9.2 Constraints

- The only open question type is the number series (decided with the product owner).
- Scoring is automatic: an open question is worth 4 points, minus 1 point per error (decided with the product owner).
- The whole application is in English, including all screens and messages.

### 9.3 Architecture References

| Arc42 Section          | Relevance to This Feature                                               |
| ---------------------- | ----------------------------------------------------------------------- |
| All                    | docs/architecture is still an empty template; nothing to reference yet |

## 10. Open Questions

| #   | Question                                                                                                                                       | Owner | Status | Resolution |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------- | ----- | ------ | ---------- |
| 1   | Story 013 ("grade open answers side by side with the model answer") assumes manual grading; should it be reworded now that open questions are scored automatically? | Peter | Open   |            |
| 2   | Is a candidate's answer of "70+" fully wrong when the model has "70" (and vice versa), i.e. 1 wrong + 1 missing = 2 errors, or should it count as 1 error? | Peter | Open   |            |
| 3   | Which spec covers examiner login and roles (FR-007)?                                                                                            | Peter | Closed | Spec 007 (examiner login and accounts). |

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
