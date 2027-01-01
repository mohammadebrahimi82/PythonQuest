# Gamified Python learning • Sprint 1

Two developers share one Django project. The starter demonstrates a course-to-learner handoff. Open AGENTS.md for the two AI prompts and the service contract. See docs/design.md for diagrams and the Sprint 1 checklist.

## Start with Docker Compose

Use Docker Desktop with Linux containers on Windows. Stop the old local server with Ctrl+C. Extract into a fresh folder. Keep your old project and SQLite file as a backup. This version creates a new PostgreSQL database. Old accounts, passwords and saved progress are not transferred.

From the directory with compose.yaml run

```powershell
docker compose up --build
```

Visit http://127.0.0.1:8000/ and use demo-learner with the random password in the first web startup log. If you miss it, open another terminal in the same folder and reset it. Run the tests there too.

```powershell
docker compose exec web python manage.py changepassword demo-learner
docker compose exec web python manage.py test
```

Choose Variables and submit 5 twice. Expect +10 then +0 XP. The demo seed has two visible lessons and one draft. Startup then publishes Python Fundamentals under the reserved demo-author account if no course with that title exists. The demo-author account has no login password. Existing courses and passwords stay unchanged.

## Course 1 · Python Fundamentals

For Teacher Studio, use your own teacher account. To create one, run `docker compose exec web python manage.py create_teacher teacher1` once and keep the generated password. If teacher1 already exists, use the recovery command below.

```powershell
docker compose exec web python manage.py changepassword teacher1
```

The following manual import is optional. It creates a separate teacher-owned copy if the starter course belongs to demo-author. Skip it if you only need the learner version.

```powershell
docker compose exec web python manage.py import_course_1 --teacher teacher1
```

Review the six drafts in Teacher studio. To publish the bundled material unchanged, run

```powershell
docker compose exec web python manage.py import_course_1 --teacher teacher1 --publish
```

Sign in as `demo-learner` and open Python Fundamentals. Each of the five lessons ends with six exercises. The sixth entry is the Number Analyzer challenge. It uses normal lesson grading and rewards. Each blank is scored separately. Run Python checks your example without awarding XP. Submit quiz grades the full exercise set.

The command matches the teacher and course title. Keep both the same when repeating it. Identical imports preserve IDs, progress and publication status. Conflicting edits stop the import. If you customize drafts, publish them individually in Teacher studio. Renaming the course frees its original title for a new copy.

The bundled `content/course_1.json` and tests contain solutions and grading cases. They are visible in this public repository, so use this material for practice. Learner pages only receive public examples before submission. No AI key is required to install or solve the course.

Run `docker compose exec web python manage.py test learning.test_course_1` to verify the import, examples and scoring.

Use docker compose down to stop services. The named PostgreSQL volume persists. Avoid the -v option because it removes stored progress. Redis entries expire after 15 minutes. Chat uses Redis for rate limiting. Leaderboards remain future work.

Local development only. Debug mode, a local database password and a per-process Django secret are configured for the demo. Only the web port is bound to localhost. Set POSTGRES_PASSWORD in a private .env before first startup to override the local default. A web restart may require signing in again.

## Work together

1. One person extracts the archive and commits the contents of PythonQuest, including .github and .gitignore, to one shared repository. Keep manage.py at the repository root. Both developers start from this same commit. Do not upload the ZIP as the only repository file.
2. The second developer clones the repository. Both run the tests and demo independently. Never exchange database volumes. To see each other's content, use the seed command, test data, or the same running demo instance.
3. Create branches feature/US-07-authoring and feature/US-02-progress. Use the prompts in AGENTS.md. Keep the first pull requests small. Each developer reviews the other's changes.
4. Meet at the first integration checkpoint as soon as manual publishing works. Create a fresh lesson in A's form and complete it in B's screen. Verify score, saved progress and repeat XP. Do this before integrating AI.
5. CI runs on pushes and pull requests once the workflow is enabled on GitHub. Locally run docker compose exec web python manage.py test tests.test_contract for the shared tests. Run docker compose exec web python manage.py migrate after pulling new migrations.

## Scope

Working base — Django login/logout, seed command, publish validation service, lesson list, quiz submission, saved attempts, completion, one-time XP, fallback explanation service and contract tests.

Accounts, learner progress, levels, streaks and badges are described below. The sample pages are deliberately small. No API keys or paid calls are needed. This foundation does not mark any full user story complete.

## Accounts, progress and rewards (TS-03, US-02, US-03)

Choose **Create a learner account** on the sign-in page. Registration only creates learners. Teacher rights are granted on the server with `create_teacher`.

The home page is the dashboard. It shows level, XP, day streak, badges and each published course with completion, last score and best score. A lesson page lists your ten newest scores.

These are proposed game rules in `rewards/rules.py`.

| Rule | Value |
|---|---|
| XP | 10 for the first complete submission of a lesson, 0 for retakes |
| Level | Starts at 1. One level per 30 XP |
| Streak | Calendar days in a row with at least one saved submission, retakes included. It stays alive until a full day is missed |
| Time zone | Days follow `TIME_ZONE` in settings, currently UTC (the day changes at 03:30 in Tehran) |
| Badges | First lesson, five lessons, a perfect score, three-day streak, seven-day streak. Earned badges are never removed |

XP, streaks and badges are calculated from saved attempts and awards, so there is no migration. Run `docker compose exec web python manage.py test accounts learning rewards`.

## Try manual authoring (US-07)

On the feature branch, rebuild the web image for the new Markdown dependencies. From the project root run

```sh
docker compose up -d --build
docker compose exec web python manage.py test
docker compose exec web python manage.py create_teacher teacher1
```

Save the generated password privately. The last command runs once per new account. For an existing teacher use `docker compose exec web python manage.py changepassword teacher1`. The seeded demo-author account is reserved for fixtures.

1. Open http://localhost:8000/studio/ and sign in as teacher1. Sign out of any learner session first.
2. Choose **New course**, enter a title and save. Add a lesson, choose a position and difficulty and paste the following example.

````markdown
## Predict the output
How much do two notebooks cost?

```python
price = 12
print(price * 2)
```
````

3. Open **Edit quiz**, then **New question**. Ask what the program prints. Enter 12 and 24, select Choice 2 and explain the multiplication. Save and choose **Preview**.
4. In a private browser window, sign in as demo-learner at http://localhost:8000/. Confirm the draft is hidden. Approve and publish in the teacher window, then refresh the learner window. Submit 24 twice and check +10 XP followed by +0 XP.
5. Publication locks the lesson and its questions to preserve existing quiz history. Review before approving. The course can still be renamed and additional lessons can be added.

This milestone covers manual authoring. AI drafting, tutor generation and published lesson revisions are outside this change. No new migrations are needed.

## Generate one quiz question with AI

This optional backend uses an HTTPS, OpenAI-compatible Chat Completions endpoint with Bearer authentication. In the same directory as compose.yaml, create a private .env file with the following three entries. Replace the example values with the exact endpoint, model ID and key from your provider. Never commit the file or share the key.

```dotenv
AI_CHAT_URL=https://provider.example/v1/chat/completions
AI_MODEL=your-model-id
AI_API_KEY=your-local-key
```

Run `docker compose up -d --build` after updating the branch. After changing only environment variables, use `docker compose up -d --force-recreate web`. The key is only used by the web backend. Manual quiz editing works without any AI settings.

In Teacher studio, open a draft lesson and choose **Edit quiz**. Enter a focus such as “Ask about the final value of x” and click **Generate question**. Check the four choices, key and explanation before saving. Each request can incur provider charges. The provider receives your instruction, lesson title, difficulty and up to 8,000 characters of lesson text. Keep sensitive information out of those fields.

Use **Preview & publish** and then **Approve and publish**. After publication, click **Open in learner view** or refresh the learner's lesson list. The server only lists lessons when both course and lesson are published. Drafts stay private.

### Diagnose AI connectivity

Run `docker compose exec web python manage.py check_ai` inside the project directory. This prints configuration checks for the team's GapGPT setup and sends an HTTPS HEAD request without an API key or lesson. A response such as 401 or 405 confirms an HTTP response was received, even when the endpoint rejects unauthenticated HEAD requests. It does not verify model access or payment status. For other providers, the GapGPT-specific checks may read False.

Generation allows 20 seconds for connection and 60 seconds per response socket operation. Network failures are never retried automatically. Keep .env private.

## US-05 · Try the learner tutor

Use the same .env and Compose directory as US-07. Run `docker compose up -d --build`. The startup command applies tutor/migrations/0001_initial.py. Keep your PostgreSQL volume. Run `docker compose exec web python manage.py test` once the app is up.

1. At http://localhost:8000/ sign in as a learner. Ask AI opens a chat. Type فارسی or English. Switch between beginner, lesson-level and deeper explanations. Use Shift+Enter for newlines.
2. In Variables, choose Ask for a hint. The server sends the published question and choices without the stored solution. The model is instructed to withhold answers, though it can independently infer them.
3. Submit a choice. Explain last answer uses the latest saved submission for that learner. Review last quiz includes the score and missed prompts. These controls are separate from fresh hints.
4. Minimize to keep your current conversation. Close or + New resets to the current page. History reopens your saved chats, including after logout. Closing does not delete chat records.
5. Use the existing GapGPT configuration for live responses. An unavailable provider yields a labeled local tip. Messages, recent context and relevant learning content go to the provider. Avoid secrets. Quota is 12 requests per learner per minute.

The programming-only scope is enforced through instructions and a structured scope decision from the model. It can misclassify topics. Review AI responses before relying on them.

## AI course and lesson drafts (US-07)

Use the same GapGPT settings as question generation. Open Teacher studio and choose **Generate course with AI**. Describe your goal, set the level and language and request 1–6 lessons with 1–6 questions each. Edit the outline before generating the lessons. Open each question to check the answer key and explanation. Select **Save course as draft**. Preview and publish lessons individually.

For an existing course, **Generate lesson with AI** appends a single draft after the last lesson. Other lessons stay unchanged. The provider receives the brief and course title or outline, without learner records. A course uses one request for the outline and one per lesson. A single lesson uses one request. Automatic repair is enabled by default. When validation flags questions, the builder sends the flagged exercises, validation messages, lesson context and other prompts together in at most one extra request per affected lesson. Uncheck the repair option to skip this request. Failed repairs leave the original editable. Unreadable lesson JSON still requires a retry.

**Check questions** validates edits without using AI. **Regenerate question** requests one replacement of the same type using the current lesson title, up to 8,000 characters of content, topic, settings and question prompts. Failed replacements keep your edits. **Delete question** removes a question from the unsaved lesson. Keep at least one per lesson. Every AI request may incur charges.

To test recovery, ask for an input-and-print lesson with Complete code and Python challenge. Remove all private tests from an input-based challenge. Check the questions, then add a private example with a different input and the expected output. Check again and save. The server validates every exercise before committing changes.

Keep the tab open until saving. If a lesson fails, retry from that lesson in the same tab. Unsaved edits disappear on reload. Check code examples, outputs and factual correctness before publishing.

## Python exercises

Docker builds the WebAssembly interpreter automatically. For local Python development without Docker, install both requirements files and build it once before running tests.

```sh
python -m pip install -r requirements.txt -r sandbox/requirements.txt
python sandbox/build.py
```

In a draft quiz, **Complete code** uses one `[[?]]` per typed answer. **Python challenge** uses one example and up to three private input/output pairs. Run Python uses a fresh WebAssembly instance with a 64 MiB memory limit, metered execution and 4096 characters of output. Basic Python and math are supported. Some imports and system operations are unavailable. The first run may take a few seconds. This configuration is for the local class project.

## Seven-phase walkthrough

Use a teacher account at /studio/ and a separate learner session at /. Keep the test lesson private until you have checked every answer. Give each question a short explanation. The automated tests use simulated AI responses. For live AI, configure AI_CHAT_URL, AI_MODEL and AI_API_KEY in your local .env before starting Compose.

| Phase | Try this | Expected result |
|---|---|---|
| 1 · Existing quizzes | Open Variables as demo-learner, answer 5 twice. | The score is 1/1 each time. Only the first completion ever earns 10 XP. |
| 2 · Fill in the blanks | Put range, 1, 6 and 0 on separate option lines. Use `for i in [[1]]([[2]], [[3]]):` and an indented print(i). Drag range and click 0 and 6. | Two correct blanks earn two points out of three. Replace 0 with 1 on retry for full credit. |
| 3 · Complete code | Set the template to `[[?]] double(x): return x * [[?]]` and enter def and 2 on separate answer lines. | def and 2 earn both points. Def misses the first point. |
| 4 · Python challenge | Ask for twice an integer. Set public input 4 and output 8, private input -3 and output -6. Try `print(8)` then `print(int(input()) * 2)`. | Run shows output without XP. Submitting the first solution passes one test. The second passes both. Private cases stay hidden. |
| 5 · AI authoring | Generate a lesson with six questions, choosing each type once. Edit one draft before saving. | All six editors appear. Learners see the lesson only after approval. |
| 6 · Debugging | Run `print(1/0)`, open Debug with AI, ask what went wrong and send a follow-up. Edit the program. | The assistant discusses the division error. A new debug session requires a fresh run. Sending saves the run and shares it with the configured provider. |
| 7 · True or false and short text | Set “Lists are immutable” to False. Ask for a loop keyword and enter for and while on separate answer lines. | False and either keyword score both points. While with a capital W misses the second point. |

For a mixed quiz, answer every question before submitting. The displayed score sums all points. Use the questions' feedback to check individual answers.
