# Feature Specification: Add True/False Question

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
| Feature ID      | 008                                                      |
| Stories         | 020                                                      |
| Status          | Implemented                                              |
| Author          | peterprinsen                                             |
| Created         | 2026-11-30                                               |
| Last updated    | 2026-11-30                                               |
| Epic / Parent   | Manage the question bank (docs/product/story-map.md)     |
| Arc42 reference | None yet (docs/architecture is still an empty template)  |

### 1.1 Problem Statement

The official IWF Technical Officials' Examination contains true/false statements next to multiple-choice questions (13 of its 110 questions). The exam so far only supports multiple-choice and open number-series questions, so those statements cannot be part of the exam.

### 1.2 Goal

An examiner can add a true/false question: a statement and whether it is true or false. Candidates answer it by choosing True or False, and it is scored automatically like a multiple-choice question. Editing and deleting work as for every other question (spec 003).

### 1.3 Non-Goals

- Explanations of the correct answer
- A third option such as "not applicable"; there are exactly two options
- Shuffling the options (True always comes first)
- A different point value (a true/false question is worth 1 point, like multiple-choice)
- Bulk import of questions from outside (done with the import command, see CLAUDE.md)

## 2. User Stories

### US-020: Add a true/false question

**As an** examiner,
**I want** to add a true/false question with the correct answer,
**so that** I can test knowledge of rules that are best expressed as a statement.

## 3. Functional Requirements

| ID     | Requirement                                                                                                              | Priority | User Story |
| ------ | ------------------------------------------------------------------------------------------------------------------------ | -------- | ---------- |
| FR-001 | The system shall let an examiner enter a statement (max 500 characters) and mark it as true or false.                    | Must     | US-020     |
| FR-002 | The system shall reject saving when the statement is empty or contains only whitespace, and show the problem.            | Must     | US-020     |
| FR-003 | The system shall reject saving when the statement is not marked true or false.                                           | Must     | US-020     |
| FR-004 | The system shall store the question as a true/false question with exactly two options, "True" and "False", of which the one matching the marked answer is correct. | Must | US-020 |
| FR-005 | The system shall show candidates the options True and False in that order, without shuffling.                            | Must     | US-020     |
| FR-006 | The system shall score a true/false answer like a multiple-choice answer: 1 point when correct, otherwise 0 (blank = 0). | Must     | US-020     |
| FR-007 | The system shall show a confirmation after saving and let the examiner add another question right away.                  | Should   | US-020     |
| FR-008 | The system shall make adding true/false questions available to examiners only.                                           | Must     | US-020     |

## 4. Acceptance Scenarios

### SC-001: Add a valid true/false question (FR-001, FR-004, FR-007)

```gherkin
Given I am logged in as an examiner
When I enter the statement "Hooking is permitted in the Snatch."
  And I mark it as false
  And I save the question
Then the question is stored with the options True (not correct) and False (correct)
  And I see a confirmation
  And I can start adding another question
```

### SC-002: Empty statement is rejected (FR-002)

```gherkin
Given I am logged in as an examiner
When I leave the statement empty and save
Then the question is not stored
  And the statement field is highlighted as missing
```

### SC-003: No answer marked is rejected (FR-003)

```gherkin
Given I am logged in as an examiner
When I enter a statement but mark neither true nor false and save
Then the question is not stored
  And I am told to mark the statement as true or false
```

### SC-004: Candidate cannot add questions (FR-008)

```gherkin
Given I am not logged in as an examiner
When I try to open the "add true/false question" page
Then I am sent to the login page
  And no question can be created
```

### SC-005: Candidates see True and False in a fixed order (FR-005)

```gherkin
Given the exam contains a true/false question
When any candidate opens that question
Then the options are shown as True first and False second
```

### SC-006: Scoring (FR-006)

```gherkin
Given a true/false question whose correct answer is True
When a candidate answers True, another answers False and a third leaves it blank
Then they score 1, 0 and 0 points
```

## 5. Domain Model

### 5.1 Entities

#### Question

Shared with specs 001-003. This spec adds the type `true-false`.

| Attribute | Type | Constraints                                   | Description                                  |
| --------- | ---- | --------------------------------------------- | -------------------------------------------- |
| type      | enum | [multiple-choice, true-false, open-number-series] | Extended here with true-false            |
| maxScore  | int  | true-false: always 1                          | Same as multiple-choice                      |

#### AnswerOption

A true/false question reuses the options of spec 001: exactly two, "True" at position 1 and "False" at position 2, one marked correct.

### 5.4 Domain Rules and Invariants

- **Two fixed options**: A true/false question always has the options "True" and "False", in that order.
- **One correct option**: Exactly one of the two options is correct.
- **No blank statement**: The statement must contain non-whitespace characters (max 500).

## 6. Non-Functional Requirements

| ID      | Category    | Requirement                                                                           |
| ------- | ----------- | ------------------------------------------------------------------------------------- |
| NFR-001 | Performance | Saving a question completes in under 1 second at p95.                                 |
| NFR-002 | Security    | Only authenticated examiners may create questions (spec 007).                         |
| NFR-003 | Security    | The correct answer is never sent to a candidate's device during the exam.             |

## 7. Edge Cases and Error Scenarios

| ID   | Scenario                                | Expected Behavior                                                |
| ---- | --------------------------------------- | ---------------------------------------------------------------- |
| EC-1 | Statement longer than 500 characters    | Rejected with a message naming the limit                         |
| EC-2 | Examiner double-clicks Save             | Only one question is created                                     |
| EC-3 | Statement only whitespace               | Treated as empty and rejected                                    |
| EC-4 | Save fails or the connection is lost    | The examiner keeps their input and can retry                     |

## 8. Success Criteria

| ID      | Criterion                                                                          |
| ------- | ---------------------------------------------------------------------------------- |
| SUC-001 | All acceptance scenarios (SC-001 to SC-006) pass.                                  |
| SUC-002 | The 13 true/false questions of the IWF 2026 examination can all be added.          |

## 9. Dependencies and Constraints

### 9.1 Dependencies

- Specs 001 and 003 (question bank, versions, editing), 005 (answering) and 006 (scoring)
- Examiner login (spec 007)

### 9.2 Constraints

- The whole application is in English, including all screens and messages.
- Exactly two options; worth 1 point (decided with the product owner).

### 9.3 Architecture References

| Arc42 Section          | Relevance to This Feature                                               |
| ---------------------- | ----------------------------------------------------------------------- |
| All                    | docs/architecture is still an empty template; nothing to reference yet |

## 10. Open Questions

| #   | Question                                                         | Owner | Status | Resolution |
| --- | ---------------------------------------------------------------- | ----- | ------ | ---------- |
| 1   | None.                                                            |       | Closed |            |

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
