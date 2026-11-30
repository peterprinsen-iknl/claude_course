# Feature Specification: Highlight Incorrectly Answered Questions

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
| Feature ID      | 010                                                                    |
| Stories         | 022                                                                    |
| Status          | Draft                                                                  |
| Author          | peterprinsen                                                           |
| Created         | 2026-11-30                                                             |
| Last updated    | 2026-11-30                                                             |
| Epic / Parent   | Review scores (docs/product/story-map.md)                              |
| Arc42 reference | 5 (Building Block View: results), 6 (Runtime View: review)             |

### 1.1 Problem Statement

Since spec 009, questions answered with full marks are light green on the review page. The questions the candidate got wrong are only recognisable by not being green, which is easy to overlook in a long list.

### 1.2 Goal

On the review page, every question that was not answered fully correctly has a light red background, so each question is clearly either green (spec 009) or red.

### 1.3 Non-Goals

- A third colour for partly correct questions (they are red, decided with the product owner)
- Colours in the results overview, the CSV export or anything the candidate sees
- A count of incorrect questions (the total and percentage already exist, spec 006)
- Configurable colours

## 2. User Stories

### US-022: See incorrect answers at a glance

**As an** examiner,
**I want** the questions the candidate did not answer fully correctly to be highlighted in red,
**so that** I can see at a glance what was answered incorrectly.

## 3. Functional Requirements

"Not answered fully correctly" means the question's final score is below its maximum score. The final score is the automatic score, or the override score when an examiner overrode it (spec 006).

| ID     | Requirement                                                                                                                                  | Priority | User Story |
| ------ | -------------------------------------------------------------------------------------------------------------------------------------------- | -------- | ---------- |
| FR-001 | The system shall show every question of an attempt on the review page with a light red background when its final score is below its maximum score. This includes wrong answers, unanswered questions and partly correct open questions. | Must | US-022 |
| FR-002 | The system shall show every question either light green (spec 009) or light red; no question keeps the normal background.                    | Must     | US-022     |
| FR-003 | The system shall base the highlight on the final score, so an override that raises a question to full marks turns it green and an override that lowers it turns it red. | Must | US-022 |
| FR-004 | The system shall apply the highlight to every question type (multiple-choice, true/false and open).                                          | Must     | US-022     |
| FR-005 | The system shall not rely on colour alone: a red question also shows the text "Not fully correct".                                           | Should   | US-022     |
| FR-006 | The system shall keep the text on the red background readable (contrast ratio of at least 4.5:1).                                            | Should   | US-022     |
| FR-007 | The system shall not show the highlight to candidates; the review page stays available to examiners only (spec 006 FR-015).                  | Must     | US-022     |

## 4. Acceptance Scenarios

### SC-001: Wrong and blank answers are red (FR-001, FR-004)

```gherkin
Given a candidate answered a multiple-choice question wrongly, a true/false question wrongly and left an open question blank
When I open the review page of the attempt
Then those three questions have a light red background
  And each shows "Not fully correct"
```

### SC-002: Partly correct answers are red (FR-001)

```gherkin
Given a candidate scored 3 of 4 points on an open question
When I open the review page
Then that question has a light red background
```

### SC-003: Every question is green or red (FR-002)

```gherkin
Given an attempt with correct, wrong, partly correct and unanswered questions
When I open the review page
Then every question is either light green or light red
  And no question has the normal background
```

### SC-004: Overrides change the colour (FR-003)

```gherkin
Given a question that was answered wrongly and is red
When I override its score to the maximum
Then the question is green
When I override a fully correct question to 0
Then that question is red
```

### SC-005: Candidates never see the colours (FR-007)

```gherkin
Given the result of an attempt has been released
When the candidate opens their link
Then the page contains no highlight
```

## 5. Domain Model

No new data. The colour is derived from the final score and maximum score of each question (`question_score`, spec 006), exactly like the green of spec 009.

### 5.4 Domain Rules and Invariants

- **Derived, never stored**: the colour of a question is always computed from the current final score.
- **Exactly one colour**: a question is green when its final score equals the maximum and red otherwise.

## 6. Non-Functional Requirements

| ID      | Category      | Requirement                                                                                  |
| ------- | ------------- | -------------------------------------------------------------------------------------------- |
| NFR-001 | Accessibility | Dark text on the light red background has a contrast ratio of at least 4.5:1 (WCAG AA).      |
| NFR-002 | Accessibility | Red and green can be told apart without colour: the labels "Full marks" and "Not fully correct" show the difference. |
| NFR-003 | Performance   | The review page of a 100-question attempt renders in under 1 second at p95.                  |

## 7. Edge Cases and Error Scenarios

| ID   | Scenario                                               | Expected Behavior                                                         |
| ---- | ------------------------------------------------------ | ------------------------------------------------------------------------- |
| EC-1 | Open question with a maximum of 4 and a score of 3     | Red                                                                       |
| EC-2 | Override equals the maximum score                      | Green, even though the automatic score was lower                          |
| EC-3 | Override lowers a fully correct question               | Red                                                                       |
| EC-4 | Result already released and then overridden            | The colour follows the new final score                                    |
| EC-5 | Unanswered open question that still scores points      | Red: the final score is below the maximum (spec 006 EC-12)                |

## 8. Success Criteria

| ID      | Criterion                                                                                              |
| ------- | ------------------------------------------------------------------------------------------------------ |
| SUC-001 | All acceptance scenarios (SC-001 to SC-005) pass.                                                      |
| SUC-002 | In a review of 100 questions the examiner can tell correct from incorrect answers at a glance.         |

## 9. Dependencies and Constraints

### 9.1 Dependencies

- Spec 006 (review page, final score, overrides)
- Spec 009 (the green highlight). **This spec changes spec 009** once implemented:
  - 009 FR-002 ("wrong, partly correct and unanswered questions keep the normal background") is replaced by FR-001 and FR-002 above.
  - 009 SC-002 and the 009 non-goal "Colouring partly correct, wrong or blank questions" no longer hold.
  - 009 EC-2 and EC-3 become red instead of "not highlighted".
  - The tests of spec 009 that assert the normal background (`test_wrong_partial_and_blank_questions_are_not_highlighted`, and the "not highlighted" assertions in `test_the_highlight_follows_overrides` and `test_fully_correct_questions_are_light_green_with_a_label`) must be updated with the implementation, and spec 009 amended.

### 9.2 Constraints

- Everything below full marks is red, partly correct included (decided with the product owner).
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
