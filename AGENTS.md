# Python learning app | Shared integration agreement v2

Use this file with the complete Django repository. Read README.md, docs/design.md, courses/services.py, learning/services.py and tests/test_contract.py before editing. If you only received this file, ask for the project ZIP or repository first. Do not create a second Django project.

## Pick the correct assignment

| Owner | Stories | Files to lead |
|---|---|---|
| D1 (A) • authoring and AI | US-07 Author a Course, US-05 Ask for an Explanation, AI core | courses/, ai_core/, tutor/, templates/courses/, templates/tutor/ |
| D2 (B) • learner and rewards | US-02 Complete a Lesson, US-03 Earn Rewards, accounts, Course 1 content and importer | content/, accounts/, learning/, rewards/, templates/learning/, templates/registration/, templates/home.html |
| Both review | Integration, tests, diagrams and configuration | config/, templates/base.html, tests/, docs/, dependencies, CI and this agreement |

Each developer owns their own app migrations. Coordinate shared edits through a small pull request first. For a tutor button on B's page, A supplies a named URL and template fragment, B adds the include after both agree on its arguments. Keep database access server-side and use Django templates. TS-01 provider selection is complete. Leave placement, quests and the separate US-12 feedback extension for later. US-02 still requires basic quiz grading.

## Required D2 deliverable

D2 must create Course 1, Python Fundamentals, and all five lessons in Sprint-1.md. Cover Introduction to Python, Variables and Data Types, Operators, Conditional Statements and Loops in order. Each lesson needs an objective, explanation, examples with expected output and six mixed exercises. Add Number Analyzer as a sixth entry with one coding challenge. D2 owns the JSON and repeatable Django import command under learning/. D1 owns the authoring interface and reviews the answer keys. The demo seed is separate. No need to wait for US-07.

Run docker compose up --build. In another terminal run docker compose exec web python manage.py test. PostgreSQL stores durable data. Redis is disposable. Only cache non-personalized validated explanations. Do not rely on a cached score, permission or XP award.

## Prompt for B to paste into an AI coding assistant

> I am developer B. Read AGENTS.md and the linked files in this repository. Run the baseline tests. First implement the Course 1 content and importer specified in Sprint-1.md. Test repeat imports. Then work on US-02. Extend the existing learner flow with course grouping, saved progress and previous scores for the signed-in learner. Use courses.services to read published content. Keep the existing submit_quiz signature and reuse rewards.services. Add a test with a newly published lesson and a second learner. Do not hard-code demo IDs or create another Lesson model. When a shared contract needs changing, explain the proposed change to both developers before applying it. Report files changed, test results and remaining work. Stop before starting US-03.

## Prompt for A

> I am developer A. Read AGENTS.md and the linked files. Run baseline tests. Start US-07 with teacher-only manual course and lesson creation, question editing and explicit approval. Call publish_lesson and ensure the course is published too. Extend the browser handoff test to start at the new teacher form and finish on B's learner screen. Preserve the learner interface. Leave live AI calls for a separate change. Report files, tests and any proposed contract changes.

## Python contracts used today

These are internal Python services. No HTTP API or separate database is required. Read the actual implementations for imports and exceptions. Derive the actor from request.user. Never trust a posted user ID, score, XP value or answer key.

| Service | Input → output and guarantees |
|---|---|
| courses.services.publish_lesson(teacher, lesson_id) | Django User with courses.change_lesson permission who owns the course → None. Raises PermissionDenied for other actors, Lesson.DoesNotExist for missing IDs, ValidationError for malformed quiz data. Only sets lesson.published. |
| courses.services.list_lessons() | List of dicts with id, course_id, title, position. Ordered by course then position. Both publication flags must be true. |
| courses.services.get_lesson(lesson_id) | Integer → dict shown below. Missing or private content raises Http404. No answer key or explanation here. |
| learning.services.submit_quiz(learner, lesson_id, answers) | Active signed-in User, integer ID and dict mapping integer question ID to choice ID (MCQ), ordered strings (blanks and typed code), or program source (coding) → attempt_id, correct, total, xp_added. Invalid submissions raise ValidationError. Inaccessible lesson raises Http404. |
| rewards.services.award_completion(completion) | Saved Completion → integer XP added. Internal call inside the submission transaction. |
| tutor.services.explain(learner, lesson_id, *, attempt_id=None, question_id=None) | Authenticated User plus either both optional IDs or neither → dict with source and text. Attempt must belong to this learner and lesson. Offline fallback only. Future source values are ai and fallback. |

Example learner payload with illustrative IDs

```json
{
  "id": 14, "course_id": 3, "title": "Variables", "difficulty": 1,
  "content": "x = 3\nx = x + 2",
  "questions": [
    {"id": 72, "prompt": "What is x now?", "choices": [
      {"id": 95, "text": "3"}, {"id": 96, "text": "5"}
    ]}
  ]
}
```

B passes {72: 96} to submit_quiz for this example. Convert form strings to integers first. Stored Attempt.answers uses JSON, so after database reload its keys are strings. First complete submission earns 10 XP even when wrong. Later attempts store scores and add zero XP. One completion per learner and lesson. One award per completion. These are proposed game rules.

For new question kinds, get_lesson adds kind and segments (plus options for FILL_BLANK) or starter_code and public examples for CODING. Each blank earns one point. A program earns one point for passing all tests. The server saves program answers as {source, passed, total}. Never send accepted answers or private tests in a learner payload.
TRUE_FALSE and SHORT_TEXT use a single string per question in submit_quiz and Attempt.answers. Each earns one point. The learner payload only adds kind. True or false uses the strings True and False. Short text is case sensitive and ignores surrounding whitespace.

## Rules for future changes

1. Use one shared schema and a separate local PostgreSQL volume per laptop. Commit migration files and sample data code. Keep real credentials and local databases out of Git.
2. Keep published question and choice IDs stable. For changes after learners submit, propose a versioning plan before modifying historical content. Restrict editing to drafts in the first UI.
3. AI creates drafts only. Validate the structure, check each key, require teacher review and keep the offline path usable. Never execute model-generated Python. Use fake provider responses in CI.
4. When either side needs a new field, agree on name, type, visibility, example and failing test together. Add compatible fields first, update both callers, then remove obsolete fields in a later reviewed change. Never weaken a test to hide a mismatch.
5. Inside the web container, run python manage.py check, python manage.py makemigrations --check --dry-run and python manage.py test before opening a pull request. Include test output and migration notes. Merge small branches after partner review. Run the handoff test again on the merged code.
