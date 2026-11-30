# Feature Specification: Examiner Login and Accounts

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
| Feature ID      | 007                                                      |
| Stories         | 018, 019                                                 |
| Status          | Implemented                                                    |
| Author          | peterprinsen                                             |
| Created         | 2026-11-30                                               |
| Last updated    | 2026-11-30                                               |
| Epic / Parent   | Manage examiner access (docs/product/story-map.md)       |
| Arc42 reference | None yet (docs/architecture is still an empty template)  |

### 1.1 Problem Statement

Examiners build the exam, invite candidates and see everyone's scores, so only trusted people may use the examiner functions. Specs 001-006 all assume a logged-in examiner, but nothing yet defines how examiners log in or how their accounts are created and removed.

### 1.2 Goal

Examiners log in with email and password and can log out. An administrator, who is an examiner with extra rights, adds and removes examiner accounts. Candidates never have an account; they only use their invite link.

### 1.3 Non-Goals

- Password reset ("forgot password") and changing a password after setup
- Promoting an examiner to administrator, or demoting one (the first administrator is created at setup)
- More than two roles (examiner, administrator) or fine-grained permissions
- Two-factor authentication and single sign-on
- Accounts for candidates
- A log of login activity visible in the application

## 2. User Stories

### US-018: Log in and log out

**As an** examiner,
**I want** to log in with my email and password and log out again,
**so that** only I can access the exam management.

### US-019: Manage examiner accounts

**As an** administrator,
**I want** to add and remove examiner accounts,
**so that** only people I choose have access.

## 3. Functional Requirements

| ID     | Requirement                                                                                                                                  | Priority | User Story |
| ------ | -------------------------------------------------------------------------------------------------------------------------------------------- | -------- | ---------- |
| FR-001 | The system shall let an examiner log in with email and password and then show the examiner home page.                                         | Must     | US-018     |
| FR-002 | The system shall show one generic error message for a wrong email or a wrong password, without revealing which one was wrong.                 | Must     | US-018     |
| FR-003 | The system shall block login for an account for 15 minutes after 5 failed attempts within 15 minutes.                                         | Must     | US-018     |
| FR-004 | The system shall let an examiner log out, after which protected pages are no longer accessible.                                              | Must     | US-018     |
| FR-005 | The system shall end a session automatically after 8 hours, or after 60 minutes of inactivity.                                               | Must     | US-018     |
| FR-006 | The system shall require a logged-in examiner for every examiner page and action (specs 001-006) and send everyone else to the login page.    | Must     | US-018     |
| FR-007 | The system shall not give candidates an account and shall not let them access examiner pages; their invite link only gives access to their own exam. | Must | US-018     |
| FR-008 | The system shall let the administrator add an examiner by entering a name and an email address, and email that person a single-use link, valid for 48 hours, to set their password. | Must | US-019 |
| FR-009 | The system shall require passwords to be at least 12 characters long.                                                                         | Must     | US-018, US-019 |
| FR-010 | The system shall let the administrator remove an examiner after a confirmation prompt; that person can no longer log in and their active sessions end immediately. | Must | US-019 |
| FR-011 | The system shall not allow the administrator to remove their own account, nor the last remaining administrator.                              | Must     | US-019     |
| FR-012 | The system shall show the administrator a list of examiners with name, email, status (invited or active) and role.                           | Should   | US-019     |
| FR-013 | The system shall let the administrator resend the set-password email to an examiner who has not set a password yet.                          | Should   | US-019     |
| FR-014 | The system shall keep the questions, invites and score overrides created by a removed examiner, still shown with their name.                 | Must     | US-019     |
| FR-015 | The system shall make adding and removing examiners available to administrators only.                                                        | Must     | US-019     |
| FR-016 | The system shall create the first administrator during the initial setup of the system, not through the application.                          | Must     | US-019     |

## 4. Acceptance Scenarios

### SC-001: Successful login (FR-001)

```gherkin
Given an active examiner account with email "anna@example.com"
When I log in with that email and the correct password
Then I see the examiner home page
```

### SC-002: Wrong credentials (FR-002)

```gherkin
Given an active examiner account with email "anna@example.com"
When I log in with a wrong password
  And later with an email that has no account
Then both times I see the same message "Email or password is incorrect"
  And I am not logged in
```

### SC-003: Lockout after repeated failures (FR-003)

```gherkin
Given an active examiner account
When 5 login attempts with a wrong password fail within 15 minutes
Then further login attempts for that account are refused for 15 minutes, even with the correct password
  And after 15 minutes I can log in again with the correct password
```

### SC-004: Log out (FR-004)

```gherkin
Given I am logged in as an examiner
When I log out
Then I see the login page
  And opening an examiner page, or going back in the browser, does not show examiner data
```

### SC-005: Session expiry (FR-005)

```gherkin
Given I am logged in as an examiner
When I do nothing for 60 minutes
Then my next action sends me to the login page
```

### SC-006: Protected pages (FR-006)

```gherkin
Given I am not logged in
When I open the question bank or the overview of scores
Then I am sent to the login page
  And after logging in I arrive at the page I asked for
```

### SC-007: Candidate has no access (FR-007)

```gherkin
Given a candidate with a valid invite link
When they open an examiner page
Then they are sent to the login page
  And the candidate cannot log in because no account exists for them
```

### SC-008: Add an examiner (FR-008)

```gherkin
Given I am logged in as an administrator
When I add the examiner "Bram Jansen" with email "bram@example.com"
Then Bram receives an email with a link to set his password
  And the examiner list shows Bram with status "invited"
When Bram opens the link and sets a valid password
Then his status becomes "active" and he can log in
```

### SC-009: Set-password link rules (FR-008)

```gherkin
Given Bram received a set-password link
When he uses the link a second time, or after 48 hours
Then he is told the link is no longer valid
  And he is told to ask the administrator for a new one
```

### SC-010: Password too short (FR-009)

```gherkin
Given I am setting my password
When I enter a password of 11 characters
Then it is rejected
  And I am told the minimum is 12 characters
```

### SC-011: Remove an examiner (FR-010)

```gherkin
Given Bram is logged in as an examiner
When the administrator removes Bram and confirms
Then Bram's next action sends him to the login page
  And Bram can no longer log in
```

### SC-012: Cannot remove self or last administrator (FR-011)

```gherkin
Given I am the only administrator
When I try to remove my own account
Then I am told this is not possible
  And my account still exists
```

### SC-013: Examiner list (FR-012)

```gherkin
Given 3 examiners, one of whom has not yet set a password
When the administrator opens the examiner list
Then all 3 are shown with name, email, status and role
  And the one without a password has status "invited"
```

### SC-014: Resend set-password email (FR-013)

```gherkin
Given Bram has status "invited"
When the administrator resends the email
Then Bram receives a new link
  And the previous link no longer works
```

### SC-015: History is kept (FR-014)

```gherkin
Given Bram created questions and overrode a score
When the administrator removes Bram
Then the questions and the override still exist
  And they are still shown as created by "Bram Jansen"
```

### SC-016: Examiner cannot manage accounts (FR-015)

```gherkin
Given I am logged in as an examiner who is not an administrator
When I try to open the examiner management page or add an examiner
Then I am denied access
```

### SC-017: First administrator (FR-016)

```gherkin
Given a newly installed system
When the initial setup is completed
Then exactly one administrator account exists
  And no page in the application lets anyone create an administrator
```

## 5. Domain Model

### 5.1 Entities

#### Examiner

A person who may use the examiner functions. This is the "examiner" referred to as `createdBy`, `overriddenBy` etc. in specs 001-006.

| Attribute    | Type     | Constraints                                    | Description                                      |
| ------------ | -------- | ---------------------------------------------- | ------------------------------------------------ |
| id           | UUID     | PK, generated                                  |                                                  |
| name         | string   | required, not blank, max 200 chars             |                                                  |
| email        | string   | required, valid email, unique (case-insensitive), max 254 chars | Used to log in                       |
| role         | enum     | [examiner, administrator]                      | Administrator is an examiner with extra rights   |
| status       | enum     | [invited, active, removed]                     | invited = no password set yet                    |
| passwordHash | string   | optional until status is active; never exposed | Password is never stored in readable form        |
| failedLogins | integer  | >= 0                                           | Recent failed attempts, for lockout              |
| lockedUntil  | datetime | optional                                       | Set when locked out                              |
| createdAt    | datetime | generated, immutable                           |                                                  |
| removedAt    | datetime | optional                                       | Set when removed                                 |

#### SetPasswordLink

| Attribute  | Type     | Constraints                                  | Description                       |
| ---------- | -------- | -------------------------------------------- | --------------------------------- |
| id         | UUID     | PK, generated                                |                                   |
| examinerId | UUID     | required, references Examiner                |                                   |
| token      | string   | required, unique, unguessable, immutable     | Part of the emailed link          |
| expiresAt  | datetime | required, 48 hours after creation            |                                   |
| usedAt     | datetime | optional                                     | Set when used; link is then dead  |

#### Session

| Attribute    | Type     | Constraints                                | Description                                  |
| ------------ | -------- | ------------------------------------------ | -------------------------------------------- |
| id           | UUID     | PK, generated                              |                                              |
| examinerId   | UUID     | required, references Examiner              |                                              |
| createdAt    | datetime | generated, immutable                       | Ends 8 hours later at the latest             |
| lastActiveAt | datetime | required                                   | Ends after 60 minutes without activity       |
| endedAt      | datetime | optional                                   | Set on logout, expiry or removal             |

### 5.2 Relationships

- An **Examiner** has many **Sessions** and, while invited, one active **SetPasswordLink**
- An **Examiner** is referenced by the questions, invites and overrides they created (specs 001-006)
- Candidates have no entity here; they are identified by their **Invite** (spec 004)

### 5.4 Domain Rules and Invariants

- **Unique email**: No two examiners share an email address (compared case-insensitively, trimmed).
- **At least one administrator**: There is always at least one active administrator.
- **No self-removal**: An administrator cannot remove their own account.
- **Soft removal**: Removing an examiner sets status "removed"; the record stays so history keeps their name. A removed examiner cannot log in and cannot have active sessions.
- **Password rule**: A password is at least 12 characters and is never stored or shown in readable form.
- **Single-use link**: A set-password link works once, within 48 hours; resending invalidates earlier links.
- **Generic failures**: Login errors never reveal whether an email has an account.
- **Candidates are not examiners**: A candidate can never hold an examiner account or session.

## 6. Non-Functional Requirements

| ID      | Category    | Requirement                                                                                                   |
| ------- | ----------- | ------------------------------------------------------------------------------------------------------------- |
| NFR-001 | Security    | Passwords are stored only as salted, slow hashes; they never appear in logs, emails or screens.               |
| NFR-002 | Security    | Set-password links and session identifiers contain at least 128 bits of randomness.                           |
| NFR-003 | Security    | Login, logout and set-password pages are only served over an encrypted connection.                            |
| NFR-004 | Security    | A removed examiner loses access immediately (no later than their next request).                               |
| NFR-005 | Security    | Login response time does not reveal whether an email address has an account.                                  |
| NFR-006 | Performance | Login completes in under 1 second at p95.                                                                     |
| NFR-007 | Privacy     | Examiner names and emails are visible only to logged-in administrators.                                       |

## 7. Edge Cases and Error Scenarios

| ID   | Scenario                                                              | Expected Behavior                                                                    |
| ---- | --------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| EC-1 | Administrator adds an email address that already has an account       | Rejected with a message that the address is already in use                           |
| EC-2 | Administrator adds an email that belongs to a removed examiner        | Rejected as in use (removed accounts are not reactivated or reused)                  |
| EC-3 | Email address with different capitalization or surrounding spaces     | Normalized when logging in and when checking for duplicates                          |
| EC-4 | Verification email cannot be delivered                                | Administrator is told; the examiner stays "invited" and the email can be resent      |
| EC-5 | Two administrators remove each other at the same time                 | At least one administrator always remains; the second removal is refused             |
| EC-6 | Examiner is removed while in the middle of saving                     | The save is refused; the examiner is sent to the login page                          |
| EC-7 | Login attempts for a non-existent email                               | Same message and same lockout behavior as for existing accounts                      |
| EC-8 | Examiner forgets their password                                       | Not supported; the administrator must remove and re-add the examiner (accepted by the product owner) |
| EC-9 | Examiner is logged in on two devices and logs out on one              | Only that session ends; the other stays until it expires                             |
| EC-10| Double-click on Add or Remove                                         | Applied once                                                                         |

## 8. Success Criteria

| ID      | Criterion                                                                                    |
| ------- | -------------------------------------------------------------------------------------------- |
| SUC-001 | All acceptance scenarios (SC-001 to SC-017) pass.                                            |
| SUC-002 | An administrator can add a new examiner who can log in within 5 minutes.                     |
| SUC-003 | No examiner page or data is reachable without a valid examiner session.                      |
| SUC-004 | A removed examiner cannot perform any action after removal.                                  |

## 9. Dependencies and Constraints

### 9.1 Dependencies

- An email sending service (shared with spec 004; not yet decided)
- Specs 001-006 depend on this spec for "logged-in examiner"

### 9.2 Constraints

- The administrator is an examiner with extra rights, not a separate role without exam access (decided with the product owner).
- The first administrator is created at initial setup.
- The whole application is in English, including all screens, messages and emails.

### 9.3 Architecture References

| Arc42 Section          | Relevance to This Feature                                               |
| ---------------------- | ----------------------------------------------------------------------- |
| All                    | docs/architecture is still an empty template; nothing to reference yet |

## 10. Open Questions

| #   | Question                                                                                                                             | Owner | Status | Resolution |
| --- | ------------------------------------------------------------------------------------------------------------------------------------ | ----- | ------ | ---------- |
| 1   | Is "remove and re-add" acceptable for a forgotten password, or should a password reset story be added to the map?                   | Peter | Closed | Password reset is not necessary; remove and re-add is accepted (confirmed 2026-11-30). |
| 2   | Should an administrator be able to promote another examiner to administrator later (currently only the first administrator exists)? | Peter | Closed | Promoting is not necessary; only the first administrator exists (confirmed 2026-11-30). |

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
