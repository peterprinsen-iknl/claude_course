# Feature Specification: Highlight Correctly Answered Questions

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

| Field           | Value                                                                  |
| --------------- | ---------------------------------------------------------------------- |
| Feature ID      | 009                                                                    |
| Stories         | 021                                                                    |
| Status          | Implemented                                                            |
| Author          | peterprinsen                                                           |
| Created         | 2026-11-30                                                             |
| Last updated    | 2026-11-30                                                             |
| Epic / Parent   | Review scores (docs/product/story-map.md)                              |
| Arc42 reference | 5 (Building Block View: results), 6 (Runtime View: review)             |

### 1.1 Problem Statement

On the review page of an attempt (spec 006) every question looks the same. With 100 questions it is hard for the examiner to see which ones the candidate answered correctly and which not.

### 1.2 Goal

On the review page, every question the candidate answered fully correctly has a light green background, so correct and incorrect answers can be told apart at a glance.

### 1.3 Non-Goals

- Colouring partly correct, wrong or blank questions green; since spec 010 these are light red
- Colours in the results overview, the CSV export or anything the candidate sees
- A count of correct questions (the total and percentage already exist, spec 006)
- Configurable colours

## 2. User Stories

### US-021: See correct answers at a glance

**As an** examiner,
**I want** the questions the candidate answered correctly to be highlighted in light green,
**so that** I can see at a glance what was answered correctly.

## 3. Functional Requirements

"Answered correctly" means the question's final score equals its maximum score: the automatic score, or the override score when an examiner overrode it (spec 006).

| ID     | Requirement                                                                                                                            | Priority | User Story |
| ------ | -------------------------------------------------------------------------------------------------------------------------------------- | -------- | ---------- |
| FR-001 | The system shall show every question of an attempt on the review page with a light green background when its final score equals its maximum score. | Must | US-021 |
| FR-002 | The system shall not highlight a question whose final score is below its maximum green: wrong, partly correct and unanswered questions are not green. (Since spec 010 they are light red instead of keeping the normal background.) | Must | US-021 |
| FR-003 | The system shall base the highlight on the final score, so an override that raises a question to full marks highlights it and an override that lowers it removes the highlight. | Must | US-021 |
| FR-004 | The system shall apply the highlight to every question type (multiple-choice, true/false and open).                                    | Must     | US-021     |
| FR-005 | The system shall not rely on colour alone: a highlighted question also shows the text "Full marks".                                     | Should   | US-021     |
| FR-006 | The system shall keep the text on the highlighted background readable (contrast ratio of at least 4.5:1).                               | Should   | US-021     |

## 4. Acceptance Scenarios

### SC-001: Correct answers are green (FR-001, FR-004)

```gherkin
Given a candidate answered a multiple-choice question, a true/false question and an open question fully correctly
When I open the review page of the attempt
Then those three questions have a light green background
  And each shows "Full marks"
```

### SC-002: Wrong, partial and blank answers are not green (FR-002)

```gherkin
Given a candidate answered one question wrongly, scored 3 of 4 on an open question and left a third question blank
When I open the review page
Then none of those three questions has a green background
  # Since spec 010 all three are light red
```

### SC-003: Overrides change the highlight (FR-003)

```gherkin
Given a question that was answered wrongly and is not green
When I override its score to the maximum
Then the question is highlighted
When I override a fully correct question to 0
Then that question is no longer highlighted
```

### SC-004: Highlight is also readable without colour (FR-005, FR-006)

```gherkin
Given a question with full marks
Then the page shows the words "Full marks" next to it
  And the text colour on the green background keeps a contrast ratio of at least 4.5:1
```

## 5. Domain Model

No new data. The highlight is derived from the final score and maximum score of each question (`question_score`, spec 006).

### 5.4 Domain Rules and Invariants

- **Derived, never stored**: whether a question is highlighted is always computed from the current final score; it cannot be out of date.

## 6. Non-Functional Requirements

| ID      | Category      | Requirement                                                                                      |
| ------- | ------------- | ------------------------------------------------------------------------------------------------ |
| NFR-001 | Accessibility | Dark text on the light green background has a contrast ratio of at least 4.5:1 (WCAG AA).        |
| NFR-002 | Performance   | The review page of a 100-question attempt renders in under 1 second at p95.                      |
| NFR-003 | Security      | The review page stays available to examiners only (spec 006 FR-015).                              |

## 7. Edge Cases and Error Scenarios

| ID   | Scenario                                                    | Expected Behavior                                                        |
| ---- | ----------------------------------------------------------- | ------------------------------------------------------------------------ |
| EC-1 | Override equals the maximum score                           | Highlighted, even though the automatic score was lower                   |
| EC-2 | Open question with a maximum of 4 and a score of 3          | Not green (red since spec 010)                                           |
| EC-3 | Question with an override that lowers the score             | Not green (red since spec 010), even though the automatic score was the maximum |
| EC-4 | Result already released and then overridden                 | The highlight follows the new final score                                |

## 8. Success Criteria

| ID      | Criterion                                                                                       |
| ------- | ----------------------------------------------------------------------------------------------- |
| SUC-001 | All acceptance scenarios (SC-001 to SC-004) pass.                                               |
| SUC-002 | In a review of 100 questions the examiner can tell correct from incorrect answers at a glance.  |

## 9. Dependencies and Constraints

### 9.1 Dependencies

- Spec 006 (review page, final score, overrides)

### 9.2 Constraints

- Light green for full marks only (decided with the product owner).
- The whole application is in English, including all screens and messages.

### 9.3 Architecture References

| Arc42 Section          | Relevance to This Feature                                                                  |
| ---------------------- | ------------------------------------------------------------------------------------------ |
| 5. Building Block View | `app/results.py` and `app/templates/result_review.html` (review page)                       |
| 6. Runtime View        | Scenario "examiner review, override and release"                                           |

## 10. Open Questions

| #   | Question | Owner | Status | Resolution |
| --- | -------- | ----- | ------ | ---------- |
| 1   | None.    |       | Closed |            |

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
