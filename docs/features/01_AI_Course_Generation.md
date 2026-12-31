# AI-powered course generation

**PythonQuest · 01 / 07 · Teacher Studio**

A teacher can turn a topic into a course outline, revise the lesson order and generate one lesson at a time. Only an explicit save creates a private draft.

## How generation works

The browser sends an outline request first. After the teacher edits the titles, it requests the lessons in sequence. This gives the teacher control over the curriculum and lets the browser keep earlier lessons when a later request fails.

| Setting | What the application accepts |
| --- | --- |
| Course scope | One to six lessons. Adding to an existing course generates one lesson without an outline request. |
| Lesson design | One to six questions per lesson. The teacher selects a format for each position in the quiz. |
| Language and level | English or Persian, with beginner, intermediate or advanced difficulty. The topic can contain up to 800 characters. |

## Interaction sequence

```mermaid
sequenceDiagram
    participant P0 as Teacher Studio
    participant P1 as Django
    participant P2 as AI provider
    participant P3 as PostgreSQL
    P0->>P1: Request a course outline
    P1->>P2: Send topic and level
    P2->>P1: Return outline
    P1->>P0: Display editable titles
    P0->>P1: Request each edited topic
    P1->>P2: Request lesson and quiz
    P2->>P1: Return structured draft
    P1->>P0: Show editable lesson
    P0->>P1: Save reviewed drafts
    P1->>P3: Write in one transaction
```

## Worked example

A teacher requests two lessons on loops. She changes the second title to “Tracing while loops” before continuing. A successful run uses three generation calls, one for the outline and one per lesson. Saving makes no further AI request.

## Implementation and storage

The generate view checks the teacher permission and course ownership. The authoring module validates JSON and enforces the requested question order. The browser holds unfinished content. On save, save_drafts creates Course, Lesson, Question and any Choice records together. For an existing course, it locks the course and appends after the highest lesson position.

## When generation stops

If Lesson 2 fails, the teacher can retry from that lesson or confirm a save of Lesson 1 alone. Saving the partial course leaves the builder. The teacher can add the missing lesson later. Copy unsaved content before reloading the page.

## Test it yourself

Choose two lessons and different question formats. Edit the second title, generate the lessons and save. Open a separate learner session. Neither draft should appear. Publish the first lesson and verify that the second stays private.

## Current limit and next step

The browser holds in-progress drafts, so closing the tab can lose work. A future version could checkpoint each validated lesson under the teacher’s account.

## Automated checks

[Shared contracts passed](https://github.com/mohammadebrahimi82/PythonQuest/actions/runs/52537061582) at [987cdae](https://github.com/mohammadebrahimi82/PythonQuest/tree/987cdae4b7cdbed24e47aba3a98c1132812625af). AI checks use simulated responses. Live GapGPT quality was not assessed.

- [`test_course_review_and_publication`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/tests/test_generation.py) — The edited outline survives generation. Only the approved lesson becomes visible.
- [`test_single_lesson_appends_without_replacing`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/tests/test_generation.py) — Adding a lesson preserves existing content and positions.

## Implementation files

- [`courses/generation.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/generation.py)
- [`ai_core/authoring.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/ai_core/authoring.py)
- [`courses/static/courses/generate.js`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/static/courses/generate.js)
