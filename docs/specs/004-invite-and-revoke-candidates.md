# Feature Specification: Invite and Revoke Candidates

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
| Feature ID      | 004                                                      |
| Stories         | 005, 007                                                 |
| Status          | Implemented                                                    |
| Author          | peterprinsen                                             |
| Created         | 2026-11-30                                               |
| Last updated    | 2026-11-30                                               |
| Epic / Parent   | Manage candidate access (docs/product/story-map.md)      |
| Arc42 reference | None yet (docs/architecture is still an empty template)  |

### 1.1 Problem Statement

The exam for new referees must be taken remotely, but not everyone should be able to take it. Examiners need a controlled way to give a specific person access, and to take that access away again when an invite was sent by mistake or a candidate is withdrawn.

### 1.2 Goal

An examiner can invite a candidate by email. The candidate receives a unique link that gives exactly one attempt at the exam, with no expiry. The examiner can revoke an invite at any time before the exam is submitted.

### 1.3 Non-Goals

- Setting an exam window or expiry date (removed from the story map)
- Candidate self-registration or accounts with passwords
- Multiple attempts per invite
- Inviting many candidates at once (bulk import)
- Taking the exam itself (stories 008-011)
- Examiner login and accounts (spec 007)

## 2. User Stories

### US-005: Invite a candidate by email

**As an** examiner,
**I want** to invite a candidate by email with a unique exam link,
**so that** the candidate can take the exam remotely.

### US-007: Revoke a candidate's access

**As an** examiner,
**I want** to revoke a candidate's access,
**so that** a link can no longer be used when it was sent by mistake or the candidate is withdrawn.

## 3. Functional Requirements

| ID     | Requirement                                                                                                              | Priority | User Story |
| ------ | ------------------------------------------------------------------------------------------------------------------------ | -------- | ---------- |
| FR-001 | The system shall let an examiner enter a candidate name and email address and send an invite.                            | Must     | US-005     |
| FR-002 | The system shall email the candidate a unique exam link that cannot be guessed.                                          | Must     | US-005     |
| FR-003 | The system shall give each invite exactly one attempt; the link stops working after the candidate submits the exam.      | Must     | US-005     |
| FR-004 | The system shall not let an invite link expire by time.                                                                  | Must     | US-005     |
| FR-005 | The system shall reject an invite when the name is empty or the email address is not valid, and show which field is wrong. | Must   | US-005     |
| FR-006 | The system shall block a new invite to an email address that already has an active (not submitted, not revoked) invite, with a message. | Should | US-005 |
| FR-007 | The system shall show the examiner a list of invites with their status: invited, started, submitted or revoked.          | Should   | US-005     |
| FR-008 | The system shall let the examiner resend the invite email for an active invite, with the same link.                      | Should   | US-005     |
| FR-009 | The system shall let the examiner revoke an invite after a confirmation prompt.                                          | Must     | US-007     |
| FR-010 | The system shall show a candidate who opens a revoked link a message that access was withdrawn, and not let them start or continue the exam. | Must | US-007 |
| FR-011 | The system shall keep the answers already given when an invite is revoked after the candidate started, and stop further answering. | Must | US-007 |
| FR-012 | The system shall not allow revoking an invite whose exam has been submitted; the result stays.                           | Must     | US-007     |
| FR-013 | The system shall make inviting and revoking available to examiners only.                                                 | Must     | US-005, US-007 |
| FR-014 | The system shall show the examiner the personal exam link of every active invite (invited or started) in the invite list, so the link can be opened or copied for testing; revoked and submitted invites show no link. | Should | US-005 |

## 4. Acceptance Scenarios

### SC-001: Invite a candidate (FR-001, FR-002, FR-007)

```gherkin
Given I am logged in as an examiner
When I enter the name "Jan de Vries" and the email "jan@example.com" and send the invite
Then Jan receives an email with a unique exam link
  And the invite appears in my list with status "invited"
```

### SC-002: Links are unique (FR-002)

```gherkin
Given I have invited two different candidates
Then their exam links are different
  And neither link can be derived from the other
```

### SC-003: Invalid invite is rejected (FR-005)

```gherkin
Given I am logged in as an examiner
When I send an invite with an empty name or the email "jan@"
Then no invite is created and no email is sent
  And the invalid field is highlighted
```

### SC-004: Duplicate active invite is blocked (FR-006)

```gherkin
Given "jan@example.com" has an active invite
When I invite "jan@example.com" again
Then no second invite is created
  And I am told that this address already has an active invite
```

### SC-005: One attempt only (FR-003)

```gherkin
Given a candidate has submitted the exam via their link
When they open the same link again
Then they cannot start or change the exam
  And they are told the exam has already been submitted
```

### SC-006: Link does not expire (FR-004)

```gherkin
Given an invite was sent 90 days ago and the exam was never started
When the candidate opens the link
Then they can start the exam
```

### SC-007: Resend invite (FR-008)

```gherkin
Given an invite with status "invited"
When I choose to resend it
Then the candidate receives the email again with the same link
```

### SC-008: Revoke before the candidate starts (FR-009, FR-010)

```gherkin
Given an invite with status "invited"
When I revoke it and confirm
Then the status becomes "revoked"
  And when the candidate opens the link they see that access was withdrawn
  And they cannot start the exam
```

### SC-009: Cancel revoking (FR-009)

```gherkin
Given an active invite
When I choose to revoke but cancel the confirmation prompt
Then the invite is still active
```

### SC-010: Revoke while the candidate is busy (FR-011)

```gherkin
Given a candidate has started the exam and answered 5 questions
When I revoke the invite
Then the candidate can no longer answer or submit
  And the 5 answers are still visible to me
```

### SC-011: Submitted invite cannot be revoked (FR-012)

```gherkin
Given a candidate has submitted the exam
When I try to revoke the invite
Then I am told this is not possible
  And the invite status stays "submitted"
```

### SC-012: Candidate cannot invite or revoke (FR-013)

```gherkin
Given I am logged in as a candidate
When I try to invite someone or revoke an invite
Then I am denied access
```

### SC-013: The examiner can see and open the link (FR-014)

```gherkin
Given I have invited "jan@example.com"
When I open the invite list
Then I see the same personal link that was emailed to Jan
  And opening it shows Jan's welcome page
When I revoke the invite
Then the list no longer shows a link for it
```

## 5. Domain Model

### 5.1 Entities

#### Invite

Gives one named candidate one attempt at the exam.

| Attribute      | Type     | Constraints                                         | Description                                  |
| -------------- | -------- | --------------------------------------------------- | -------------------------------------------- |
| id             | UUID     | PK, generated                                       |                                              |
| candidateName  | string   | required, not blank, max 200 chars                  |                                              |
| candidateEmail | string   | required, valid email address, max 254 chars        |                                              |
| token          | string   | required, unique, unguessable, immutable            | Part of the exam link                        |
| status         | enum     | [invited, started, submitted, revoked]              |                                              |
| createdBy      | UUID     | required, references an examiner                    |                                              |
| createdAt      | datetime | generated, immutable                                |                                              |
| startedAt      | datetime | optional                                            | Set when the candidate starts the exam       |
| submittedAt    | datetime | optional                                            | Set when the candidate submits               |
| revokedAt      | datetime | optional                                            | Set when the examiner revokes                |

### 5.2 Relationships

- An **Invite** is created by exactly one examiner
- An **Invite** belongs to one candidate (identified by name and email) and gives one attempt
- An **Invite** has at most one exam attempt with answers (defined in stories 008-011)

### 5.4 Domain Rules and Invariants

- **One attempt**: An invite gives at most one exam attempt.
- **Status flow**: invited -> started -> submitted; invited or started -> revoked. Submitted and revoked are final.
- **No revoke after submit**: A submitted invite can never become revoked.
- **One active invite per email**: An email address has at most one invite that is invited or started.
- **Unique token**: No two invites share a token; a token is never reused.
- **Revoked is final**: A revoked invite can never become active again; a new invite is needed.

## 6. Non-Functional Requirements

| ID      | Category    | Requirement                                                                                          |
| ------- | ----------- | ---------------------------------------------------------------------------------------------------- |
| NFR-001 | Security    | Exam links contain at least 128 bits of randomness and cannot be guessed or enumerated.              |
| NFR-002 | Security    | Only authenticated examiners may invite, resend and revoke.                                          |
| NFR-003 | Security    | A revoked link stops giving access immediately (no later than the candidate's next request).         |
| NFR-004 | Performance | Sending an invite is confirmed to the examiner in under 2 seconds at p95 (email delivery may follow).|
| NFR-005 | Privacy     | Candidate name, email and personal link are visible to examiners only.                               |

## 7. Edge Cases and Error Scenarios

| ID   | Scenario                                              | Expected Behavior                                                                  |
| ---- | ----------------------------------------------------- | ---------------------------------------------------------------------------------- |
| EC-1 | Email cannot be delivered (bounce / mail service down)| Examiner is told the email failed; invite stays and can be resent                  |
| EC-2 | Examiner double-clicks Send or Revoke                 | The action is applied once                                                         |
| EC-3 | Email address has different capitalization or spaces  | Normalized (trimmed, case-insensitive) when checking for duplicates                |
| EC-4 | Candidate submits at the moment the examiner revokes  | One outcome wins; the invite never ends up both submitted and revoked              |
| EC-5 | Candidate opens an unknown or malformed link          | Generic "link not valid" message; no information about existing invites            |
| EC-6 | Candidate forwards the link to someone else           | Not prevented; accepted risk (see open question 2)                                 |
| EC-7 | Examiner revokes an already revoked invite            | Treated as success; nothing changes                                                |

## 8. Success Criteria

| ID      | Criterion                                                                           |
| ------- | ----------------------------------------------------------------------------------- |
| SUC-001 | All acceptance scenarios (SC-001 to SC-012) pass.                                   |
| SUC-002 | An examiner can invite a candidate in under 1 minute.                               |
| SUC-003 | A revoked link can never be used to start or continue an exam.                      |

## 9. Dependencies and Constraints

### 9.1 Dependencies

- An email sending service (not yet decided)
- Taking the exam (stories 008-011), which defines "started" and "submitted"
- Examiner login / role-based access (spec 007)

### 9.2 Constraints

- One attempt per invite and no expiry on links (decided with the product owner).
- The exam must be takeable remotely, without the candidate creating an account.
- The whole application is in English, including all screens, messages and the invite email.

### 9.3 Architecture References

| Arc42 Section          | Relevance to This Feature                                               |
| ---------------------- | ----------------------------------------------------------------------- |
| All                    | docs/architecture is still an empty template; nothing to reference yet |

## 10. Open Questions

| #   | Question                                                                                                              | Owner | Status | Resolution |
| --- | --------------------------------------------------------------------------------------------------------------------- | ----- | ------ | ---------- |
| 1   | Which spec covers examiner login and roles (FR-013)?                                                                  | Peter | Closed | Spec 007 (examiner login and accounts). |
| 2   | Is it acceptable that anyone with the link can take the exam (no extra identity check besides the link)?              | Peter | Open   |            |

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
