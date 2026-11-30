# Feature Specification: Edit and Delete Questions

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
| Feature ID      | 003                                                      |
| Stories         | 003                                                      |
| Status          | Implemented                                                    |
| Author          | peterprinsen                                             |
| Created         | 2026-11-30                                               |
| Last updated    | 2026-11-30                                               |
| Epic / Parent   | Manage the question bank (docs/product/story-map.md)     |
| Arc42 reference | None yet (docs/architecture is still an empty template)  |

### 1.1 Problem Statement

Questions in the exam question bank (specs 001 and 002) will contain mistakes or become outdated when the TCRR changes. Examiners need to correct and remove questions without invalidating the answers and scores of candidates who already took the exam.

### 1.2 Goal

An examiner can edit and delete questions. Changes apply to exams started afterwards; answers already given keep the question as it was when answered, and their scores do not change.

### 1.3 Non-Goals

- Adding questions (specs 001 and 002)
- TCRR chapter tags
- Restoring deleted questions
- Changing the type of a question (multiple-choice vs. open)
- Re-scoring existing answers after an edit (the examiner can override scores via story 014)
- A visible version history of a question

## 2. User Stories

### US-003: Edit and delete questions

**As an** examiner,
**I want** to edit and delete questions,
**so that** I can correct mistakes and keep the question bank up to date.

## 3. Functional Requirements

| ID     | Requirement                                                                                                                                       | Priority | User Story |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------- | -------- | ---------- |
| FR-001 | The system shall let an examiner open an existing question (multiple-choice, true/false or open number series) and change its fields, applying the same validation rules as when adding (specs 001, 002 and 008). | Must | US-003 |
| FR-002 | The system shall not allow the type of an existing question to be changed.                                                                        | Must     | US-003     |
| FR-003 | The system shall apply a saved edit to exams started afterwards only; answers already given keep the version of the question as it was when answered, and their scores do not change. | Must | US-003 |
| FR-004 | The system shall let an examiner delete a question after a confirmation prompt; the question disappears from the question bank and from exams started afterwards. | Must | US-003 |
| FR-005 | The system shall keep the answers and scores of candidates who already answered a deleted question, including the question as it was when answered. | Must     | US-003     |
| FR-006 | The system shall show a warning when an examiner edits or deletes a question that candidates have already answered.                               | Should   | US-003     |
| FR-007 | The system shall make editing and deleting questions available to examiners only.                                                                 | Must     | US-003     |
| FR-008 | The system shall not change an exam that is in progress when its questions are edited or deleted meanwhile.                                       | Should   | US-003     |

## 4. Acceptance Scenarios

### SC-001: Edit a question (FR-001)

```gherkin
Given I am logged in as an examiner
  And a multiple-choice question exists
When I open the question, change the text of option 2 and save
Then the question shows the new option text in the question bank
```

### SC-002: Invalid edit is rejected (FR-001)

```gherkin
Given I am logged in as an examiner
  And I am editing a multiple-choice question
When I clear the question text and save
Then the changes are not stored
  And the question text field is highlighted as missing
```

### SC-003: Type cannot be changed (FR-002)

```gherkin
Given I am logged in as an examiner
When I open an existing multiple-choice question for editing
Then there is no way to change it into an open question
```

### SC-004: Answered question keeps old version and score (FR-003, FR-005)

```gherkin
Given a candidate answered a multiple-choice question and scored 1 point
When an examiner changes the correct option of that question and saves
Then the candidate's result still shows the question and options as they were when answered
  And the candidate's score is still 1 point
  And a candidate who starts an exam afterwards sees the edited question
```

### SC-005: Delete a question (FR-004)

```gherkin
Given I am logged in as an examiner
  And a question exists that no candidate has answered
When I delete the question and confirm
Then the question no longer appears in the question bank
  And it is not part of exams started afterwards
```

### SC-006: Cancel deletion (FR-004)

```gherkin
Given I am logged in as an examiner
When I choose to delete a question but cancel the confirmation prompt
Then the question still exists
```

### SC-007: Deleted question keeps answers and scores (FR-005)

```gherkin
Given a candidate answered a question
When an examiner deletes that question
Then the candidate's answer and score remain available in the results
  And the result still shows the question text
```

### SC-008: Warning on answered question (FR-006)

```gherkin
Given a question has been answered by at least one candidate
When I start editing or deleting it
Then I see a warning that candidates have already answered it
  And I can still continue
```

### SC-009: Candidate cannot edit or delete (FR-007)

```gherkin
Given I am logged in as a candidate
When I try to edit or delete a question
Then I am denied access
  And the question is unchanged
```

### SC-010: Exam in progress is unaffected (FR-008)

```gherkin
Given a candidate is halfway through an exam that contains question Q
When an examiner edits Q and deletes another question in that exam
Then the candidate still sees the original Q and the other question until the exam is submitted
```

## 5. Domain Model

### 5.1 Entities

#### Question

Extends the Question entity of specs 001 and 002.

| Attribute | Type     | Constraints                                          | Description                                  |
| --------- | -------- | ---------------------------------------------------- | -------------------------------------------- |
| version   | integer  | required, starts at 1, increases by 1 on each edit   | Identifies which version a candidate answered |
| deletedAt | datetime | optional                                             | Set when deleted; hidden from bank and new exams |
| updatedAt | datetime | generated                                            | Last edit time                               |

#### QuestionVersion

An immutable snapshot of a question (text, options or series) as it was at a given version.

| Attribute  | Type     | Constraints                   | Description                              |
| ---------- | -------- | ----------------------------- | ---------------------------------------- |
| questionId | UUID     | required, references Question |                                          |
| version    | integer  | required, unique per question |                                          |
| content    | structure| required, immutable           | Text plus answer options / correct series |
| createdAt  | datetime | generated, immutable          |                                          |

### 5.2 Relationships

- A **Question** has one or more **QuestionVersions**; the highest version is the current one
- A candidate's answer refers to one specific **QuestionVersion**

### 5.4 Domain Rules and Invariants

- **Immutable history**: A QuestionVersion that candidates have answered is never changed or removed.
- **Scores are stable**: Editing or deleting a question never changes the score of an existing answer.
- **Type is fixed**: The type of a question never changes after creation.
- **Soft delete**: Deleting a question hides it from the bank and new exams but keeps its versions.
- **Same validity rules**: Every version satisfies the invariants of specs 001 and 002.

## 6. Non-Functional Requirements

| ID      | Category    | Requirement                                                                           |
| ------- | ----------- | ------------------------------------------------------------------------------------- |
| NFR-001 | Performance | Saving an edit or deleting a question completes in under 1 second at p95.             |
| NFR-002 | Security    | Only authenticated examiners may edit or delete questions.                            |
| NFR-003 | Integrity   | An edit or delete is applied completely or not at all; no partially changed question. |

## 7. Edge Cases and Error Scenarios

| ID   | Scenario                                                       | Expected Behavior                                                              |
| ---- | -------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| EC-1 | Two examiners edit the same question at the same time          | The second save is rejected with a message that the question changed; their input is kept so they can reapply |
| EC-2 | Examiner edits a question without changing anything            | No new version is created                                                      |
| EC-3 | Examiner deletes a question that is already deleted            | Treated as success; nothing changes                                            |
| EC-4 | Examiner double-clicks Save or Delete                          | The action is applied once                                                     |
| EC-5 | Connection is lost while saving                                | Examiner keeps their input and can retry; the question is unchanged            |
| EC-6 | Edit is saved at the moment a candidate starts an exam         | The candidate gets either the old or the new version, never a mix              |

## 8. Success Criteria

| ID      | Criterion                                                                                  |
| ------- | ------------------------------------------------------------------------------------------ |
| SUC-001 | All acceptance scenarios (SC-001 to SC-010) pass.                                          |
| SUC-002 | No score of an existing answer changes as a result of editing or deleting a question.      |

## 9. Dependencies and Constraints

### 9.1 Dependencies

- Spec 001 (multiple-choice questions) and spec 002 (open number series questions)
- Exams and candidate answers (stories 008-011) to define "answered" and "started"
- Examiner login / role-based access (spec 007)

### 9.2 Constraints

- Edits apply to exams started afterwards; existing answers and scores are kept (decided with the product owner).
- The whole application is in English, including all screens and messages.

### 9.3 Architecture References

| Arc42 Section          | Relevance to This Feature                                               |
| ---------------------- | ----------------------------------------------------------------------- |
| All                    | docs/architecture is still an empty template; nothing to reference yet |

## 10. Open Questions

| #   | Question                                                                                                      | Owner | Status | Resolution |
| --- | ------------------------------------------------------------------------------------------------------------- | ----- | ------ | ---------- |
| 1   | Should deleted questions be restorable later?                                                                 | Peter | Closed | No; deleted questions cannot be restored (confirmed 2026-11-30). |
| 2   | Which spec covers examiner login and roles (FR-007)?                                                          | Peter | Closed | Spec 007 (examiner login and accounts). |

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
