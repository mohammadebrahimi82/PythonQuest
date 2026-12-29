import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from courses.models import Course


class DraftRecovery(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser(username="author"))
        self.spec = dict(topic="Loops", level=1, language="English", question_count=1,
                         kinds=["CODING"], title="Course", lesson_count=2, topics=["Intro", "Loops"])
        self.question = dict(kind="CODING", prompt="Double the number", explanation="Multiply by 2",
                             starter_code="", stdin_0="4", stdout_0="8", stdin_1="0", stdout_1="0")
        self.lesson = dict(title="Intro", content="Double", questions=[self.question])

    def post(self, action, **kwargs):
        return self.client.post("/studio/generate/", dict(self.spec, action=action, **kwargs),
                                content_type="application/json")

    @patch("ai_core.authoring.complete")
    def test_fix_missing_output_without_regenerating(self, provider):
        provider.return_value = json.dumps(dict(self.lesson, questions=[
            dict(self.question, stdin_2="3", stdout_2="")]))
        response = self.post("lesson", number=2)
        self.assertEqual(response.status_code, 200)
        second = response.json()
        lessons = [self.lesson, second]
        invalid = self.post("save", lessons=lessons)
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("Lesson 2, question 1", invalid.json()["error"])
        self.assertIn("Private test 2", invalid.json()["error"])
        self.assertFalse(Course.objects.exists())
        second["questions"][0]["stdout_2"] = "6"
        self.assertEqual(self.post("save", lessons=lessons).status_code, 200)
        self.assertEqual(Course.objects.get().lessons.count(), 2)
        provider.assert_called_once()

    def test_unused_third_test_and_zero_output(self):
        self.question.update(stdin_3="", stdout_3="")
        self.assertEqual(self.post("save", lesson_count=1, lessons=[self.lesson]).status_code, 200)
        course = Course.objects.get()
        self.assertFalse(course.published)
        tests = course.lessons.get().questions.get().spec["tests"]
        self.assertEqual(len(tests), 2)
        self.assertEqual(tests[1]["stdout"], "0")
