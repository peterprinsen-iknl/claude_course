---
name: update-arc42
description: >
  Update the arc42 architecture documentation in docs/architecture/ so it reflects the
  current state of the codebase. Spawns one subagent per arc42 section (all in parallel),
  each of which reads the code and specs and rewrites only its own section file, then
  checks the result for consistency. Use after code or spec changes, or when the user asks
  to refresh, update or sync the architecture documentation. Pass section numbers (for
  example 5,6 or 8-10) to update only some sections.
argument-hint: "[optional section numbers, e.g. 5,6 or 8-10; default: all 12]"
disable-model-invocation: true
allowed-tools: Agent, Read, Glob, Grep, Edit, Write, Bash(ls *), Bash(cat *), Bash(git log *), Bash(git status *), Bash(git diff *), Bash(grep *)
---

# Update the arc42 architecture documentation

You bring `docs/architecture/` in line with the code as it is **now**. The documentation follows
the arc42 template: `00-table-of-contents.md` plus one file per section (`01-…` to `12-…`).

Sections to update: `$ARGUMENTS`. If empty, update all 12. Accept `5,6`, `8-10` and `5 6` forms
(a hyphen between exactly two numbers is an inclusive range).

## Principles (these apply to you and to every subagent)

- **Facts come from the repository, never from imagination.** Everything stated must be traceable to code, specs
  (`docs/specs/`), the story map (`docs/product/story-map.md`), `CLAUDE.md`, config or git history. If something is
  not decided or not present, say so in the document ("No deployment configuration exists yet") instead of inventing it.
- **Describe what is, not what was planned.** Specs describe intent; the code is the truth. When they disagree, document
  the code and mention the difference in the section on risks or in the report.
- **Merge, don't wipe.** Read the existing section first. Keep content that is still correct (including hand-written
  rationale), fix what is outdated, remove what no longer exists, add what is missing.
- **Keep the template's headings and order** so the document stays recognisable arc42. Delete HTML-comment hints and
  empty placeholder rows once filled; leave no `[diagram placeholder …]` behind.
- **Diagrams as Mermaid** code blocks (GitHub renders them). Keep them small and correct; every box and arrow must
  correspond to something that exists.
- **Concise and specific.** Tables and short paragraphs. Name real files, modules, routes, tables and config keys, in
  backticks, so readers can find them. Write in English.
- Each subagent edits **only its own file**. That is what makes parallel work safe.

## Step 1 - Prepare (do this yourself, quickly)

1. Read `CLAUDE.md`, `docs/architecture/00-table-of-contents.md`, and list `docs/architecture/`, `app/`, `app/templates/`,
   `tests/`, `docs/specs/`.
2. Run `git log --oneline -15` and `git status --short` to see recent change and uncommitted work.
3. Skim the existing section files so you know which are still templates and which have content.
4. Write a **context brief** (about 25 lines) that you will paste into every subagent prompt. It must contain:
   - what the system is and who uses it (one paragraph),
   - the stack and how it is run and tested,
   - a module map: each file in `app/` with a one-line purpose,
   - the persistence picture (database file, migrations, main tables),
   - external interfaces (email, PDF import, browser),
   - where the specs and story map live and the number of specs,
   - the repository root as an absolute path.
   Only include facts you have just verified from files. Do not paste whole files.

## Step 2 - Spawn one subagent per section, all in ONE message

Make a single response containing one `Agent` tool call per selected section so they run concurrently. Use
`subagent_type: "general-purpose"`. Give each a short `description` ("arc42 section 5") and this prompt skeleton:

```
You are updating ONE section of the arc42 architecture documentation for this repository.

Repository root: <absolute path>
Your file (the only file you may edit): docs/architecture/<NN-name>.md
Today's date: <date>

<context brief>

Rules:
- Read your file first, then read the code, specs and config you need to verify every statement. Start with the
  "Where to look" list below, then follow imports and grep further as needed.
- Facts only, traceable to the repository. If something is absent or undecided, say so explicitly.
- Merge with existing content: keep what is still true, fix what is outdated, remove what no longer exists.
- Keep the template's headings and order. Remove placeholder rows and HTML comments you have filled in.
- Diagrams: Mermaid only, small, and every element must exist in the code.
- Reference real files, modules, routes, tables and config keys in backticks. English, concise, tables where useful.
- Do not edit any other file. Do not run tests or change code.

Your section: <number and title>
What this section must contain: <section guidance>
Where to look: <section sources>

When finished, reply in at most 150 words with: (1) what you changed, (2) statements you could not verify and a
human should confirm, (3) any fact that other sections must stay consistent with (for example a term, a module
name or a decision number).
```

### Section guidance and sources

| # | File | Must contain | Where to look |
|---|------|--------------|---------------|
| 1 | `01-introduction-and-goals.md` | Requirements overview (the user-visible capabilities, grouped by story-map activity, with story numbers); 3-5 top quality goals in priority order with motivation, taken from the specs' NFRs and the actual design; stakeholders and their expectations | `docs/product/story-map.md`, `docs/specs/*.md` (sections 1 and 6), `CLAUDE.md` |
| 2 | `02-architecture-constraints.md` | Technical constraints (language, framework, database, runtime, OS used for development, email/SMTP dependency); organisational constraints (course setting, spec-first workflow, who decides); conventions (naming, spec and story numbering, append-only migrations, English-only UI, test naming) | `CLAUDE.md`, `requirements.txt`, `app/__init__.py`, `app/migrations.py`, `.gitignore`, `.claude/` |
| 3 | `03-system-scope-and-context.md` | Business context (examiners, administrators, candidates, the source of the exam questions, email recipients) with inputs/outputs per partner; technical context (HTTP/browser, SMTP, SQLite file, PDF import files) mapped to the business interfaces; one Mermaid context diagram each | `app/__init__.py`, `app/mail.py`, `app/exam.py`, `app/auth.py`, `app/importer.py`, `app/cli.py` |
| 4 | `04-solution-strategy.md` | Key technology decisions with rationale; top-level decomposition (how `app/` is divided); how each quality goal from section 1 is achieved (table); organisational decisions (spec-driven development, tests per spec, commit practice) | whole `app/` tree, `tests/`, `docs/specs/`, `CLAUDE.md`, `git log` |
| 5 | `05-building-block-view.md` | Level 1: every module of `app/` grouped into building blocks, with a Mermaid diagram of the dependencies (derive from the `import` lines); Level 2 for the architecturally significant blocks (at least authentication, question bank, exam taking, scoring/results, persistence/migrations, import/seeding) with purpose, key functions and interfaces; Level 3 only where it earns its place | all `app/*.py`, `app/templates/`, import statements |
| 6 | `06-runtime-view.md` | The key scenarios as Mermaid sequence diagrams with the real routes and functions: examiner login with lockout; adding and editing a question (versioning); inviting a candidate; taking the exam (start, autosave, resume, submit and scoring in one transaction); examiner review, override and release; first start with default questions | `app/auth.py`, `app/questions.py`, `app/qbank.py`, `app/invites.py`, `app/exam.py`, `app/scoring.py`, `app/results.py`, `app/seed.py` |
| 7 | `07-deployment-view.md` | How the application is run today (commands, processes, files such as `instance/exam.sqlite` and `instance/secret_key`), every environment variable and config key with its default and meaning, the mail and HTTPS requirements, and an honest statement of what deployment tooling does not exist | `app/__init__.py`, `app/mail.py`, `CLAUDE.md`, repo root files, `.github/` |
| 8 | `08-cross-cutting-concepts.md` | One subsection per concept actually implemented: security (sessions, password hashing, tokens, CSRF, lockout, no-store caching, HTTPS cookie flag), persistence and migrations (`transaction()`, `PRAGMA user_version`), question versioning and soft delete, double-submit protection, time handling (`clock`), error handling, email, configuration, testing approach, language (English only), data import | `app/auth.py`, `app/security.py`, `app/db.py`, `app/migrations.py`, `app/clock.py`, `app/qbank.py`, `app/mail.py`, `tests/conftest.py` |
| 9 | `09-architecture-decisions.md` | A numbered ADR list (ADR-001 ...): title, status, context, decision, consequences; only decisions that are evident from the repository or its history (for example SQLite, server-side sessions, versioned questions, soft delete, personal token links, fixed 80% pass mark, scoring at submit time, default question set in the repository); keep existing ADR numbers stable and never renumber | `docs/specs/*.md` (constraints, open-question resolutions), `CLAUDE.md`, `git log`, `app/migrations.py` |
| 10 | `10-quality-requirements.md` | A quality tree (Mermaid or list) and concrete quality scenarios (stimulus, response, measure) taken from the specs' non-functional requirements, each marked with whether a test or a code mechanism covers it; point out requirements with no coverage | `docs/specs/*.md` (section 6), `tests/`, `app/` |
| 11 | `11-risks-and-technical-debt.md` | Risks and debt found in the repository, each with impact and a suggested mitigation: for example single-writer SQLite, mail not configured, HTTPS only by configuration, public exam content, open questions in specs, unsupported question formats (see the open issue about skipped questions), TODO/FIXME comments, missing deployment automation, specs that differ from the code | `docs/specs/*.md` (open questions), `grep -rn "TODO\|FIXME" app tests`, `app/`, `CLAUDE.md` |
| 12 | `12-glossary.md` | Every domain and technical term used in the specs and code, alphabetically: examiner, administrator, candidate, invite, attempt, question, question version, multiple-choice, true/false, open question, number series, entry, automatic score, override, release, pass mark, default questions, and so on; each with a one-sentence definition and where it appears in code | `docs/product/story-map.md`, `docs/specs/*.md`, `app/` |

## Step 3 - Integrate and verify (after all subagents have reported)

1. Read each subagent's report. Collect the "could not verify" items and the cross-section facts.
2. Check consistency across the updated files and fix small mismatches yourself (a term spelled two ways, a module named
   differently, an ADR referenced in section 4 that does not exist in section 9, a quality goal in section 10 that is
   missing from section 1). Use `Edit`; do not rewrite sections wholesale.
3. Run these mechanical checks and fix what they find:
   - leftover placeholders: `grep -n "diagram placeholder\|^|  *|  *|$\|<!--" docs/architecture/*.md`
   - every file path in backticks that points into `app/`, `tests/` or `docs/` exists (extract them with grep, test them
     with `ls`)
   - every Mermaid block opens and closes (`grep -c '```mermaid'` equals the number of closing fences that follow them)
4. Update `00-table-of-contents.md`: keep the list, and add a line "Last updated: <date>, from commit <short hash>"
   (use `git log -1 --format=%h`). Do not change the section titles.

## Step 4 - Report to the user

Give a short summary:
- which sections were updated, in one line each (what changed),
- the **open points that need a human**: unverified statements from the subagents, and any place where the specs and the
  code disagree,
- the files changed (`git status --short docs/architecture`).

Do not commit or push. Tell the user the changes are in the working tree and wait for them to ask for a commit.

## If something goes wrong

- A subagent fails or returns nothing: rerun just that section with the same prompt (do not redo the others).
- Two sections contradict each other and the repository does not settle it: keep the statement that has code evidence,
  list the conflict in your report, and mention it in section 11.
- A source you expected is missing (for example no `.github/` workflows): document the absence, do not guess.
