# Project 05 • Sprint 1 design

## System boundary and use cases

One Django app suite, one PostgreSQL schema and a disposable Redis cache for explanations, server-rendered pages. The arrows show dependency direction. AI features are planned. The legacy explain helper provides local text. Chat uses the shared AI client.

```mermaid
flowchart TD
    Teacher --> A["US-07 Author and publish"]
    A --> C["Courses"]
    Learner --> L["US-02 Complete lesson"]
    L --> C
    L --> R["US-03 Earn rewards"]
    Learner --> T["US-05 Ask for help"]
    T --> Cache[("Redis cache")]
    C --> DB[("PostgreSQL")]
    L --> DB
    R --> DB
    T --> C
    T --> L
    A -.-> AI["AI core"]
    T -.-> AI
    AI -.-> Provider["Selected provider"]
```

## Class relationships and database

```mermaid
classDiagram
    User "1" --> "*" Course : owns
    Course "1" --> "*" Lesson
    Lesson "1" --> "*" Question
    Question "1" --> "*" Choice
    User "1" --> "*" Attempt
    Lesson "1" --> "*" Attempt
    User "1" --> "*" Completion
    Lesson "1" --> "*" Completion
    Completion "1" --> "0..1" LessonAward
```

The initial migrations define exact field types. Course and Lesson have separate publication flags. Lesson position is unique per course. Attempt stores selected IDs as JSON and the server-calculated score. Completion is unique per learner and lesson. LessonAward has a unique completion reference. Preserve records needed for later analytics. A learner's assessed skill level and game XP level will be separate concepts.

## Handoff sequence

```mermaid
sequenceDiagram
    actor Teacher
    participant Courses
    participant Learning
    participant Rewards
    actor Learner
    Teacher->>Courses: Review and publish
    Learner->>Learning: Open lesson
    Learning->>Courses: get_lesson
    Courses-->>Learning: Published content and choices
    Learning-->>Learner: Quiz without key
    Learner->>Learning: Submit choice IDs
    Learning->>Learning: Validate and save attempt
    Learning->>Rewards: Award completion
    Rewards-->>Learning: 10 or 0 XP
    Learning-->>Learner: Score and earned XP
```

## Sprint board

| Owner | Work left | Acceptance evidence |
|---|---|---|
| A | US-07 manual authoring, AI drafts, teacher approval | New reviewed course reaches B's screen. Draft and unauthorized access tests pass. |
| A | AI core and US-05 lesson help and mistake explanations | In-place explanations tailored to learner knowledge. Mock timeout and malformed output. |
| D2 | Course 1 | Deliver all five Python Fundamentals lessons, the final challenge and 31 exercises per Sprint-1.md. |
| B | Accounts and US-02 lessons | Register, return after logout and see scores and progress. Other users see their own history. |
| B | US-03 rewards | Display XP, levels, streaks and badges. Test retries, midnight and missed days. |
| Both | Release | Fresh setup, reviewed PRs, CI, demo, updated diagrams and evidence. |

Provider selection is complete. Next sprint candidates include US-01 placement and US-04 quests. US-06 friends and US-08 analytics remain mandatory later. The full project also requires documented design and tests for AI quiz generation, adaptive review, authoring and written-answer feedback.

## Accounts, progress and rewards • TS-03, US-02, US-03

Registration creates a user without permissions. The teacher role is the existing courses.change_lesson permission. The dashboard reads published lessons through courses.services.lesson_index and adds only the signed-in learner's attempts and completions.

```mermaid
flowchart LR
    View["learning.views.home"] --> Progress["learning.progress"]
    Progress --> Courses["courses.services"]
    Progress --> Saved[("Attempt and Completion")]
    View --> Summary["rewards.services.reward_summary"]
    Summary --> Saved
    Summary --> Award[("LessonAward")]
    Summary --> Rules["rewards.rules"]
```

Levels, streaks and badges are derived on each request from saved rows. No new tables or changes to submit_quiz and award_completion signatures. See learning/test_progress.py, rewards/test_rewards.py, rewards/test_rules.py and accounts/test_accounts.py.

## AI decisions to record before live integration

For each feature record problem, inputs, response schema, checks, failure behavior and evidence. Authoring should request a lesson draft and structured questions, validate types and choices, then require human review for factual correctness. Tutor requests should include only relevant lesson context, skill band and any verified mistake. Fall back to local help on failure. Keep credentials server-side. Record response time and cost without personal data. Add prompt examples and tests for timeouts, invalid JSON and misleading answers.

## Manual authoring • US-07

The studio uses the existing courses.change_lesson permission plus course ownership. Teacher provisioning grants no Django admin privileges. The course owner comes from the session. A teacher can rename a course, add ordered lesson drafts and edit draft quizzes. The editor supports two to four distinct choices and one correct key. Preview and the learner page share the same sanitized Markdown renderer. Python fences are highlighted as text and never executed.

Draft writes and publication lock the lesson row in a transaction. The existing publish_lesson service validates the answer keys. The studio also publishes the parent course in that transaction. Other draft lessons remain private. Learning and reward interfaces are unchanged. See courses/tests/test_studio.py for the teacher-to-learner regression test.

## AI question draft

A teacher can request a practice question about their own draft lesson. The backend sends bounded lesson context and optional focus to a configured Chat Completions provider. The versioned system prompt lives in ai_core/prompts/question_v1.txt. The returned JSON must include a prompt, four unique nonempty choices, a one-based integer key and an explanation. The teacher verifies factual correctness. No AI output is executed or saved automatically. A manual save rechecks ownership, publication state and form validation. Network calls run outside database transactions with a 20-second connection timeout and a 60-second response socket timeout. Failed requests leave the manual editor available. Tests simulate the HTTP response, malformed keys, duplicate choices, timeouts, unavailable credentials and unauthorized access.

## US-05 learner tutor

Conversation belongs to a learner and optionally references a published lesson, question and submitted attempt. Each Turn stores one user message and one rendered-at-read-time plain source reply. Rows are kept in PostgreSQL until removed. History is filtered by signed-in user. A conversation keeps its original scope even when a client sends replacement IDs. The prompt is versioned in tutor/prompts/tutor_v1.txt.

The AI client receives the current message, bounded excerpts of four previous AI turns and server-selected study context. No account identifiers are needed. The model returns a programming or unrelated scope plus answer text. Only sanitized content is rendered. Invalid responses and provider errors produce labeled local tips. Hints exclude stored solutions. Review verifies question, learner, lesson and submission relationships first. Prior submission reviews never become history in a new hint. Explanation level defaults to lesson difficulty until placement exists and can be overridden by the learner.

For D2 integration, preserve the chat_widget and question_button template includes and pass the current learner's latest Attempt as review. No changes to grading or rewards are required. Run tutor.tests and tests.test_contract. Manual checks should include real provider language quality, topic refusal and requests for spoilers.

## AI course and lesson generation

Teachers can turn learning goals into an ordered outline and editable lesson drafts. The outline prompt takes the brief, level, language and counts and returns a title and ordered topic strings. The lesson prompt adds the reviewed outline and position or existing course title. The JSON result contains Markdown and the requested number of four-choice questions with one-based keys and explanations.

Each model call runs outside database transactions. The server validates shapes, lengths, counts and distinct options on receipt and again after teacher edits. Teacher review checks factual accuracy. The browser holds intermediate drafts so failed lessons can be retried individually. A single database transaction saves the draft set and locks an existing course while appending. The existing publication checks still apply. See courses/tests/test_generation.py for mocked provider tests and the publishing handoff.
