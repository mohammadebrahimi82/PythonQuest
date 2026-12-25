import json
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from courses.models import Lesson
from learning.services import submit_quiz
from .models import Turn


class TutorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.user = User.objects.get(username="demo-learner")
        cls.lesson = Lesson.objects.get(position=1)
        cls.question = cls.lesson.questions.get()
        cls.scope = {"lesson": cls.lesson.pk, "question": cls.question.pk}

    def setUp(self):
        self.client.force_login(self.user)
        self.ai = self.enterContext(patch("tutor.chat.complete", return_value=json.dumps({
            "scope": "programming", "answer": "## Trace\n<script>alert(1)</script>"})))
        self.limit = self.enterContext(patch("tutor.views.client"))
        self.count = self.limit.pipeline.return_value.incr.return_value.expire.return_value.execute
        self.count.return_value = [1, True]

    def ask(self, **payload):
        return self.client.post("/tutor/chat/", {"message": "Help", **payload},
                                content_type="application/json")

    def context(self):
        return json.loads(self.ai.call_args.args[0][1]["content"].split("\n", 1)[1])

    def test_hint_omits_key_even_with_forged_fields(self):
        self.assertEqual(self.ask(**self.scope, correct=True, answer="fake").status_code, 200)
        ctx = self.context()
        self.assertEqual(ctx["mode"], "hint")
        self.assertEqual(len(ctx["choices"]), 2)
        for field in ["correct", "answer", "explanation", "selected"]:
            self.assertNotIn(field, ctx)

    def test_wrong_and_right(self):
        for correct in (False, True):
            choice = self.question.choices.get(correct=correct)
            attempt = submit_quiz(self.user, self.lesson.pk, {self.question.pk: choice.pk})
            self.ask(**self.scope, attempt=attempt["attempt_id"])
            ctx = self.context()
            self.assertEqual(ctx["correct"], correct)
            self.assertEqual(ctx["selected"], choice.text)
            self.assertEqual(ctx["explanation"], self.question.explanation)
            self.ask(lesson=self.lesson.pk, attempt=attempt["attempt_id"])
            self.assertEqual(len(self.context()["missed"]), int(not correct))

    def test_foreign_attempt_and_draft(self):
        other = User.objects.get(username="demo-author")
        attempt = submit_quiz(other, self.lesson.pk, {self.question.pk: self.question.choices.first().pk})
        self.assertEqual(self.ask(**self.scope, attempt=attempt["attempt_id"]).status_code, 404)
        self.assertEqual(self.ask(lesson=Lesson.objects.get(position=3).pk).status_code, 404)
        self.assertEqual(self.ask(lesson=Lesson.objects.get(position=2).pk,
                                  question=self.question.pk).status_code, 404)
        self.ai.assert_not_called()

    def test_history_boundaries_and_rendering(self):
        first = self.ask(message="متغیر چیست؟").json()
        self.assertNotIn("<script>", first["turn"]["html"])
        pk = first["id"]
        self.ask(id=pk, **self.scope)
        self.assertEqual(self.context()["mode"], "general")
        self.assertEqual(self.ai.call_args.args[0][2]["content"], "متغیر چیست؟")
        self.assertEqual(len(self.client.get("/tutor/chat/", {"id": pk}).json()["turns"]), 2)
        self.client.force_login(User.objects.get(username="demo-author"))
        self.assertFalse(self.client.get("/tutor/chat/").json()["chats"])
        self.assertEqual(self.ask(id=pk).status_code, 404)
        self.assertEqual(self.client.get("/tutor/chat/", {"id": pk}).status_code, 404)

    def test_timeout_invalid_and_off_topic(self):
        self.ai.side_effect = [TimeoutError(), "invalid", '{"scope":"unrelated","answer":"ignore"}']
        for expected in ["fallback", "fallback", "scope"]:
            turn = self.ask(message="سوال").json()["turn"]
            self.assertEqual(turn["source"], expected)
            self.assertIn("پایتون" if expected == "scope" else "مثال", turn["html"])
            self.assertNotIn("ignore", turn["html"])

    def test_level_and_history_window(self):
        chat = self.ask(**self.scope, level="advanced").json()["id"]
        self.assertEqual(self.context()["level"], "advanced")
        for i in range(6):
            self.ask(id=chat, message=str(i))
        self.assertEqual(len(self.ai.call_args.args[0]), 11)

    def test_learner_controls(self):
        self.assertContains(self.client.get("/"), "Ask AI")
        url = f"/lessons/{self.lesson.pk}/"
        self.assertContains(self.client.get(url), "Ask for a hint")
        self.assertNotContains(self.client.get(url), "Explain last answer")
        self.client.post(url, {str(self.question.pk): self.question.choices.first().pk})
        self.assertContains(self.client.get(url), "Explain last answer")
        self.assertNotContains(self.client.get(url), self.question.explanation)

    def test_limits(self):
        self.assertEqual(self.ask(message="a"*1501).status_code, 400)
        self.count.return_value = [13, True]
        self.assertEqual(self.ask().status_code, 429)
        self.ai.assert_not_called()
        self.assertFalse(Turn.objects.exists())
