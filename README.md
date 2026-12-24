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

Choose Variables and submit 5 twice. Expect +10 then +0 XP. The demo seed has two visible lessons and one draft. D2 must deliver the separate five-lesson Course 1 described in Sprint-1.md.

Use docker compose down to stop services. The named PostgreSQL volume persists. Avoid the -v option because it removes stored progress. Redis entries expire after 15 minutes. The offline tutor service exercises the cache and can run without it after startup. Live AI and leaderboard features remain future work.

Local development only. Debug mode, a local database password and a per-process Django secret are configured for the demo. Only the web port is bound to localhost. Set POSTGRES_PASSWORD in a private .env before first startup to override the local default. A web restart may require signing in again.

## Work together

1. One person extracts the archive and commits the contents of PythonQuest, including .github and .gitignore, to one shared repository. Keep manage.py at the repository root. Both developers start from this same commit. Do not upload the ZIP as the only repository file.
2. The second developer clones the repository. Both run the tests and demo independently. Never exchange database volumes. To see each other's content, use the seed command, test data, or the same running demo instance.
3. Create branches feature/US-07-authoring and feature/US-02-progress. Use the prompts in AGENTS.md. Keep the first pull requests small. Each developer reviews the other's changes.
4. Meet at the first integration checkpoint as soon as manual publishing works. Create a fresh lesson in A's form and complete it in B's screen. Verify score, saved progress and repeat XP. Do this before integrating AI.
5. CI runs on pushes and pull requests once the workflow is enabled on GitHub. Locally run docker compose exec web python manage.py test tests.test_contract for the shared tests. Run docker compose exec web python manage.py migrate after pulling new migrations.

## Scope

Working base — Django login/logout, seed command, publish validation service, lesson list, quiz submission, saved attempts, completion, one-time XP, fallback explanation service and contract tests.

Still to build — registration, role management, AI provider client, AI draft review, tutor UI, learner progress views, levels, streaks and badges. The sample pages are deliberately small. No API keys or paid calls are needed. This foundation does not mark any full user story complete.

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

Generation allows 20 seconds for connection and 60 seconds per response socket operation. Requests are never retried automatically. Keep .env private.
