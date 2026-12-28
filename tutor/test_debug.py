import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from ai_core.client import DraftError
from courses.models import Course
from learning.models import Attempt
from .models import Conversation


class DebugTests(TestCase):
    def setUp(self):
        teacher = User.objects.create_superuser(username="teacher")
        self.learner = User.objects.create_user(username="reader")
        self.client.force_login(self.learner)
        course = Course.objects.create(title="Python", teacher=teacher, published=True)
        self.lesson = course.lessons.create(title="Numbers", position=1, published=True, content="Divide.")
        self.q = self.lesson.questions.create(kind="CODING", prompt="Find the reciprocal",
            explanation="SECRET_KEY", spec={"starter_code": "", "tests": [
                {"stdin": "1", "stdout": "1.0", "hidden": False},
                {"stdin": "128", "stdout": "PRIVATE_TEST", "hidden": True}]})
        self.ai = self.enterContext(patch("tutor.chat.complete"))
        self.ai.return_value = json.dumps({"scope": "programming", "answer": "Check the divisor."})

    def run_program(self, source="print(1/int(input()))"):
        return self.client.post("/python/run/", {"question": self.q.pk, "source": source,
                                                "stdin": "0"}).json()["debug"]

    def send(self, **data):
        payload = dict(lesson=self.lesson.pk, question=self.q.pk, message="Help")
        return self.client.post("/tutor/chat/", payload | data, content_type="application/json")

    def test_run_is_opt_in_and_followups_preserve_context(self):
        token = self.run_program()
        self.ai.assert_not_called()
        self.assertFalse(Conversation.objects.exists())
        response = self.send(debug=token)
        self.assertEqual(response.status_code, 200)
        chat_id = response.json()["id"]
        self.assertEqual(self.send(id=chat_id, message="Why?").status_code, 200)
        for call in self.ai.call_args_list:
            ctx = call.args[0][1]["content"]
            self.assertIn("ZeroDivisionError", ctx)
            self.assertIn("print(1/int(input()))", ctx)
            self.assertNotIn("SECRET_KEY", ctx)
            self.assertNotIn("PRIVATE_TEST", ctx)
        self.assertEqual(self.client.get("/tutor/chat/", {"id":chat_id}).json()["mode"], "debug")
        self.assertFalse(Attempt.objects.exists())
        self.client.force_login(User.objects.create_user(username="another"))
        self.assertEqual(self.send(id=chat_id).status_code, 404)

    def test_tampering_wrong_question_and_owner(self):
        token = self.run_program()
        self.assertEqual(self.send(debug=token + "x").status_code, 400)
        self.assertEqual(self.send(debug=token, question=self.q.pk+1).status_code, 400)
        self.assertEqual(self.send(debug=token, attempt=1).status_code, 400)
        self.client.force_login(User.objects.create_user(username="other"))
        self.assertEqual(self.send(debug=token).status_code, 400)
        self.ai.assert_not_called()

    def test_fallback_and_private_lesson(self):
        token = self.run_program()
        self.ai.side_effect = DraftError("offline")
        result = self.send(debug=token, message="چرا؟").json()["turn"]
        self.assertEqual(result["source"], "fallback")
        self.assertIn("صفر", result["html"])
        self.lesson.published = False
        self.lesson.save()
        self.assertEqual(self.send(debug=token).status_code, 404)

    def test_successful_run_uses_real_output(self):
        token = self.run_program('print("result", 44)')
        self.assertEqual(self.send(debug=token, output="fake").status_code, 200)
        self.assertEqual(Conversation.objects.get().debug_run["output"], "result 44\n")
