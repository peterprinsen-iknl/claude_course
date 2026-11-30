# Feature Specification: Add Multiple-Choice Question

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
| Feature ID      | 001                                                      |
| Stories         | 001                                                      |
| Status          | Implemented                                                    |
| Author          | peterprinsen                                             |
| Created         | 2026-11-30                                               |
| Last updated    | 2026-11-30                                               |
| Epic / Parent   | Manage the question bank (docs/product/story-map.md)     |
| Arc42 reference | None yet (docs/architecture is still an empty template)  |

### 1.1 Problem Statement

The Nederlandse Gewichthefbond has no exam for new referees on the IWF TCRR. Before an exam can be built, an examiner needs a way to put multiple-choice questions into the system.

### 1.2 Goal

An examiner can create a multiple-choice question consisting of question text, exactly 3 answer options and exactly one marked correct answer. The question is stored and ready to be used in an exam.

### 1.3 Non-Goals

- Open questions (story 002)
- Editing and deleting questions (story 003)
- TCRR chapter tags
- Images or video in questions
- Explanations or TCRR references on questions
- Per-question point values
- Multiple correct answers
- Bulk import of questions

## 2. User Stories

### US-001: Add a multiple-choice question

**As an** examiner,
**I want** to add a multiple-choice question with exactly one correct answer,
**so that** I can build up a question bank for the TCRR referee exam.

## 3. Functional Requirements

| ID     | Requirement                                                                                                  | Priority | User Story |
| ------ | ------------------------------------------------------------------------------------------------------------ | -------- | ---------- |
| FR-001 | The system shall let an examiner enter question text (max 500 characters) and exactly 3 answer options (max 400 characters each). | Must     | US-001     |
| FR-002 | The system shall require the examiner to mark exactly one option as correct.                                 | Must     | US-001     |
| FR-003 | The system shall reject saving when the question text or any option is empty, and show which field is missing. | Must   | US-001     |
| FR-004 | The system shall store the saved question as a multiple-choice question, available for later use in an exam. | Must     | US-001     |
| FR-005 | The system shall show a confirmation after saving and let the examiner add another question right away.     | Should   | US-001     |
| FR-006 | The system shall make adding questions available to examiners only, not to candidates.                       | Must     | US-001     |
| FR-007 | The system shall reject a question in which two options have identical text.                                 | Could    | US-001     |

## 4. Acceptance Scenarios

### SC-001: Add a valid question (FR-001, FR-002, FR-004, FR-005)

```gherkin
Given I am logged in as an examiner
  And I am on the "add multiple-choice question" page
When I enter a question text and 3 different answer options
  And I mark option 2 as correct
  And I save the question
Then the question is stored as a multiple-choice question with option 2 as the correct answer
  And I see a confirmation
  And I can start adding another question
```

### SC-002: Empty option is rejected (FR-003)

```gherkin
Given I am logged in as an examiner
  And I have entered a question text and marked one option as correct
When I leave option 3 empty and save
Then the question is not stored
  And option 3 is highlighted as missing
```

### SC-003: No correct answer marked is rejected (FR-002)

```gherkin
Given I am logged in as an examiner
  And I have entered a question text and 3 answer options
When I save without marking a correct option
Then the question is not stored
  And I am told to mark exactly one option as correct
```

### SC-004: Candidate cannot add questions (FR-006)

```gherkin
Given I am logged in as a candidate
When I try to open the "add multiple-choice question" page
Then I am denied access
  And no question can be created
```

### SC-005: Identical options are rejected (FR-007)

```gherkin
Given I am logged in as an examiner
When I enter two options with the same text and save
Then the question is not stored
  And I am told that options must be different
```

## 5. Domain Model

### 5.1 Entities

#### Question

A multiple-choice exam question in the question bank.

| Attribute | Type     | Constraints                      | Description                     |
| --------- | -------- | -------------------------------- | ------------------------------- |
| id        | UUID     | PK, generated                    |                                 |
| type      | enum     | [multiple-choice]                | Extended by story 002 (open)    |
| text      | string   | required, max 500 chars, not blank | The question as shown to candidates |
| createdAt | datetime | generated, immutable             |                                 |
| createdBy | UUID     | required, references an examiner |                                 |

#### AnswerOption

One of the answers offered for a multiple-choice question.

| Attribute  | Type    | Constraints                       | Description                  |
| ---------- | ------- | --------------------------------- | ---------------------------- |
| id         | UUID    | PK, generated                     |                              |
| questionId | UUID    | required, references Question     |                              |
| text       | string  | required, max 400 chars, not blank | Shown to candidates         |
| isCorrect  | boolean | required                          | True for exactly one option per question |
| position   | integer | required, 1-3                     | Display order                |

### 5.2 Relationships

- A **Question** has exactly 3 **AnswerOptions**
- An **AnswerOption** belongs to exactly one **Question**
- A **Question** is created by exactly one examiner

### 5.4 Domain Rules and Invariants

- **Three options**: A multiple-choice question always has exactly 3 answer options.
- **One correct answer**: Exactly one answer option of a multiple-choice question is marked correct.
- **No blank text**: Question text and option text must contain non-whitespace characters.
- **Unique options**: Option texts within one question must be different.

## 6. Non-Functional Requirements

| ID      | Category    | Requirement                                                                 |
| ------- | ----------- | --------------------------------------------------------------------------- |
| NFR-001 | Performance | Saving a question completes in under 1 second at p95.                       |
| NFR-002 | Security    | Only authenticated examiners may create questions.                          |
| NFR-003 | Security    | User-entered text is escaped when displayed so it cannot execute as markup or script. |

## 7. Edge Cases and Error Scenarios

| ID   | Scenario                                   | Expected Behavior                                                   |
| ---- | ------------------------------------------ | ------------------------------------------------------------------- |
| EC-1 | Question or option text exceeds the limit  | Rejected with a message naming the field and the limit              |
| EC-2 | Examiner double-clicks Save                | Only one question is created                                        |
| EC-3 | Text consists only of whitespace           | Treated as empty and rejected                                       |
| EC-4 | Connection is lost while saving            | Examiner keeps their input and can retry; no partial question is stored |

## 8. Success Criteria

| ID      | Criterion                                                            |
| ------- | -------------------------------------------------------------------- |
| SUC-001 | All acceptance scenarios (SC-001 to SC-005) pass.                    |
| SUC-002 | An examiner can add a valid question in under 1 minute.             |

## 9. Dependencies and Constraints

### 9.1 Dependencies

- Examiner login / role-based access (spec 007)

### 9.2 Constraints

- Exactly 3 answer options per question (decided with the product owner).
- The whole application is in English, including all screens and messages.

### 9.3 Architecture References

| Arc42 Section          | Relevance to This Feature                                       |
| ---------------------- | --------------------------------------------------------------- |
| All                    | docs/architecture is still an empty template; nothing to reference yet |

## 10. Open Questions

| #   | Question                                               | Owner | Status | Resolution |
| --- | ------------------------------------------------------ | ----- | ------ | ---------- |
| 1   | Which spec covers examiner login and roles (FR-006)?   | Peter | Closed | Spec 007 (examiner login and accounts). |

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
