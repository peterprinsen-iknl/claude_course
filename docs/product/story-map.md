# User Story Map: TCRR Referee Exam

## Goal
Give the Nederlandse Gewichthefbond a remote online exam on the IWF TCRR (Technical Competition Rules and Regulations) so new referees can be examined consistently, anywhere, anytime.

## Primary User
Two equal users: the examiner (federation administrator) who builds the exam, grants access and reviews scores, and the candidate (new referee) who takes the exam remotely.

## Story Map

### Manage examiner access
| #   | Story                                                                                         |
| --- | --------------------------------------------------------------------------------------------- |
| 018 | As an examiner, I can log in with my email and password, and log out again.                   |
| 019 | As an administrator, I can add and remove examiner accounts, so only people I choose have access. |

### Manage the question bank
| #   | Story                                                                                         |
| --- | --------------------------------------------------------------------------------------------- |
| 001 | As an examiner, I can add a multiple-choice question with one correct answer.                 |
| 002 | As an examiner, I can add an open question together with a model answer.                      |
| 020 | As an examiner, I can add a true/false question with the correct answer.                      |
| 003 | As an examiner, I can edit and delete questions.                                              |

### Manage candidate access
| #   | Story                                                                                         |
| --- | --------------------------------------------------------------------------------------------- |
| 005 | As an examiner, I can invite a candidate by email with a unique exam link.                    |
| 007 | As an examiner, I can revoke a candidate's access.                                            |

### Take the exam
| #   | Story                                                                                         |
| --- | --------------------------------------------------------------------------------------------- |
| 008 | As a candidate, I can open my link and read the exam instructions before starting.            |
| 009 | As a candidate, I can answer multiple-choice, true/false and open questions, without a time limit. |
| 010 | As a candidate, my answers are autosaved so I can resume after losing connection.             |
| 011 | As a candidate, I can submit my exam and see a confirmation.                                  |

### Review scores
| #   | Story                                                                                         |
| --- | --------------------------------------------------------------------------------------------- |
| 012 | As an examiner, multiple-choice and true/false answers are graded automatically.                |
| 013 | As an examiner, open number-series answers are scored automatically against the correct series. |
| 014 | As an examiner, I can override any score and add a note explaining why.                       |
| 015 | As an examiner, I can see an overview of all candidates' scores, with filter, sort and CSV export. |
| 016 | As an examiner, I can see whether a candidate passed, with the pass mark fixed at 80%.        |
| 017 | As a candidate, I can see my final result once the examiner has finished grading.             |
| 021 | As an examiner, I can see at a glance which questions the candidate answered correctly, because they are highlighted in light green. |
| 022 | As an examiner, I can see at a glance which questions the candidate answered incorrectly, because they are highlighted in red. |
