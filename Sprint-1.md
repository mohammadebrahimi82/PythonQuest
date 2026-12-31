# Sprint 1 | Gamified Python learning

**Goal** A teacher can draft, review and publish Python material. A learner can study it, ask for help, complete a quiz and earn persistent rewards. D2 can create the first course before the teacher interface is ready.

## Task board

| Owner | Work | Estimate | Evidence required |
|---|---|---:|---|
| D1 | US-07 Author a Course | 13 | Teacher creates and edits courses, lessons and questions manually or from AI drafts. Only reviewed and published content reaches learners. |
| D1 | US-05 Ask for an Explanation | 5 | Help inside a lesson and after a mistake. Adapt to skill level and handle provider failure. |
| D1 | TS-02 AI core | 5 | Backend client, environment keys, versioned prompts, validation, caching, timeout and mocked tests. |
| D2 | US-02 Complete a Lesson | 8 | See published content, study, submit answers, view score and return to saved progress. |
| D2 | US-03 Earn Rewards | 5 | XP, level, streak and badges survive login. Test repeats, day boundaries and missed days. |
| D2 | TS-03 Accounts and foundation | 8 | Registration, roles, permissions and dashboard. Verify Compose startup from a fresh clone. |
| D2 | Course 1 content and import | 5 | Five lessons, a final challenge, 31 reviewed exercises and a repeatable import tested on both laptops. |
| Both | Integration and release | Included | Review each other's changes, update diagrams, run CI and demonstrate the full flow. |

D1 has 23 estimated points and D2 has 26 including the new content task. These are planning estimates. Reassess after the first lesson. TS-01 is complete. US-01 placement and US-04 quests are deferred. US-06 and US-08 remain required later. US-12 as a separate feature is deferred. Four of eight mandatory use cases are targeted. Verify the one-third effort goal against a fresh estimate of the whole backlog.

## D2 must deliver Course 1 — Python Fundamentals

| Order | Lesson | Topics | Difficulty |
|---|---|---|---|
| 1 | Introduction to Python | Syntax, print(), comments | 1 |
| 2 | Variables and Data Types | Assignment, int, float, str, bool | 1 |
| 3 | Operators and Expressions | Arithmetic, comparison, logical operators | 2 |
| 4 | Conditional Statements | if, elif, else | 2 |
| 5 | Loops | for, while, range() | 3 |
| 6 | Final Boss — Number Analyzer | Minimum, maximum, sum and parity | 3 |

- [ ] D2 writes each learning objective, a 100–200 word explanation, two or three examples with expected output, and six mixed exercises per core lesson. Finish with one coding challenge in lesson 6. Include four distinct choices and one key per multiple-choice question, and a reason for each answer. Store the objective, examples and outputs in Lesson.content.
- [ ] D2 commits content/course_1.json and learning/management/commands/import_course_1.py. The existing demo seed is separate. Do not count it as Course 1.
- [ ] Use course title, ordered lessons and nested questions and choices. Map to the existing Course, Lesson, Question and Choice fields. Use position for lesson order. Keep answer keys server-side.
- [ ] Import to a dedicated course as drafts in one transaction. Reject invalid data. Repeating the command on identical input must not create duplicates. Preserve existing attempts and IDs. Stop on conflicting edits.
- [ ] D1 reviews answer keys and examples. D2 uses publish_lesson for approved lessons and sets the course publication flag. Commit the import instructions and tests so D1 can reproduce the same content locally.

## Proposed sequence for ten working days

| Days | D1 | D2 | Shared check |
|---|---|---|---|
| 1–2 | Manual draft form and study data contract | Course 1 lesson 1 and importer, accounts | Import once on each laptop, repeat without duplicates. |
| 3–5 | Teacher review and publishing | Lessons 2–3, quiz and progress | Publish a new lesson in D1's form and complete it in D2's viewer. |
| 6–8 | AI drafts, tutor and timeout handling | Lessons 4–5, XP, levels, badges and streaks | Review all 31 exercises and test attempts from two learners. |
| 9–10 | AI tests and design evidence | Reward and import tests | Fresh setup, partner review, live demo and sprint report. |

## Review template

- Dates, names, release commit and CI link — ____
- Accepted stories and evidence, completed points and remaining estimate — ____
- Course 1 review, lesson count, question count and repeat-import result — ____
- Demo results for draft privacy, AI outage, saved scores and duplicate XP — ____
- Open defects, owners, retrospective and next sprint — ____
