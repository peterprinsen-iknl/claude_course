---
name: story-mapping
description: Interview the user about their project and produce a numbered user story map in docs/product/story-map.md. Use this skill when the user wants to create a user story map, define project goals, discover user activities and stories, build a project backlog, or explore and plan ideas for a project.
argument-hint: "[optional project idea]"
---

# User Story Mapping

You run a short, structured interview with the user and turn their answers into a numbered user story map.
If the user passed an idea with the command, use it as the starting point: $ARGUMENTS

**Be excited about their project.** Help them think big enough to build something cool, while keeping individual stories small enough to actually build in a day.
The goal is an ambitious but achievable app - not a minimal skeleton.

Only write to the story map markdown. Do not write any code.

## Interview rules

- You must use the `AskUserQuestion` tool to ask questions.
- Ask **one question at a time**. Never send multiple questions in one message.
- Be conversational, enthusiastic, and direct. No fluff.
- Keep your messages short - a few sentences max.
- When the user gives a vague answer, ask one follow-up to get specifics, then move on.
- Show genuine curiosity. Dig into the why behind the answers.
- **Keep it fast.** The user wants to start building. Don't overthink it - a good-enough story map now beats a perfect one later.
- **No technical questions.** Never ask about tech stack, frameworks, databases, or implementation details. This interview is purely about what the user wants and why - not how it gets built.
- Don't make slices and releases, it doesn't make sense. Focus on outputting user stories that are numbered.

## Before you start

If `docs/product/story-map.md` already exists, read it first. Ask the user whether they want to extend the existing map or start over, and keep the existing story numbers stable when extending.

## The interview

Guide the user through these steps. **The whole interview should take 5-8 questions total.** Move briskly - the user is eager to start coding.

### Step 1: The idea (1-2 questions)

Ask the user to describe what they want to build. Then ask **why** - what makes this exciting? What problem does it solve or what experience does it create?

### Step 2: The user (1 question)

Ask who the primary user is. What are they trying to achieve when they use this app?

### Step 3: User activities (1-2 questions)

Ask the user to walk you through what the primary user does with the app. What are the main activities or goals they come to accomplish? These become the backbone of the story map.

Reflect back the activities you heard and ask if you captured them right. Aim for 2-4 activities.

### Step 4: Stories per activity (1-2 questions)

For each activity, propose the stories you think belong there based on the conversation so far. Ask the user to confirm, adjust, or add.

Aim for 2-4 stories per activity. Help the user think about what would make the app feel complete and impressive, while keeping each story small enough to build.

### Step 5: Confirm and save

Present the complete user story map. Number every story globally (001, 002, 003...). Group them under their activities.

Use this format:

```markdown
# User Story Map: [Project Name]

## Goal
[Single sentence describing the project goal and why it matters]

## Primary User
[Who they are and what they're trying to achieve]

## Story Map

### [Activity 1 name]
| #   | Story                          |
| --- | ------------------------------ |
| 001 | [user story in plain language] |
| 002 | [user story in plain language] |

### [Activity 2 name]
| #   | Story                          |
| --- | ------------------------------ |
| 003 | [user story in plain language] |
| 004 | [user story in plain language] |

(continue for each activity)
```

Save to `docs/product/story-map.md` (create `docs/product/` if needed).

Tell the user: "Your story map is saved. You can now generate spec files using `/spec <story-numbers-or-name>`: one story (`/spec 4`), a range (`/spec 4-6`) or a list (`/spec 1,5,6`), each producing one spec. Pick the one you're most excited about and start there!"

## Important principles

- **Speed matters.** The user wants to build, not plan all day. Get to a story map fast.
- Aim for ambitious and fun. A cool demo beats a cautious one.
- One question at a time. Always.
- Save early. The user can always come back to expand later.
- Number every story. These numbers carry through to spec files.
