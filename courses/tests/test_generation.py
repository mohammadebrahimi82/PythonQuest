import json
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from ai_core.client import DraftError
from courses.models import Course, Lesson, Question
from learning.services import submit_quiz


class AuthoringTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("create_teacher", "teacher", stdout=StringIO())
        cls.teacher = User.objects.get(username="teacher")
        cls.other = User.objects.create_user("student")
        cls.course = Course.objects.create(teacher=cls.teacher, title="Python", published=True)
        cls.url = f"/studio/{cls.course.pk}/generate/"
        cls.plan = {"title": "Python", "topics": ["Numbers", "Loops"]}
        cls.question = {"prompt": "2 + 3?", "choices": ["1", "3", "4", "5"],
                        "key": 4, "explanation": "Two plus three equals five."}
        cls.lesson = {"title": "Numbers", "content": "## Sum\nAdd two numbers.",
                      "questions": [cls.question]}

    def setUp(self):
        self.client.force_login(self.teacher)
        self.ai = self.enterContext(patch("ai_core.authoring.complete"))

    def post(self, action, url="/studio/generate/", **fields):
        payload = dict(action=action, topic="Teach Python", level=1, language="Persian",
                       lesson_count=2, question_count=1)
        payload.update(fields)
        return self.client.post(url, payload, content_type="application/json")

    def test_course_review_and_publication(self):
        self.ai.side_effect = [json.dumps(self.plan), json.dumps(self.lesson), json.dumps(self.lesson)]
        plan = self.post("outline").json()
        self.assertEqual(plan, self.plan)
        plan["topics"][1] = "While loops"
        drafts = [self.post("lesson", number=n, **plan).json() for n in [1, 2]]
        self.assertEqual(drafts[1]["title"], "While loops")
        self.assertIn("Persian", self.ai.call_args.args[0][1]["content"])
        self.assertFalse(Lesson.objects.exists())
        drafts[0]["content"] = "Teacher edit"
        result = self.post("save", lessons=drafts, title="New", published=True, teacher=self.other.pk)
        self.assertEqual(result.status_code, 200)
        course = Course.objects.get(title="New", teacher=self.teacher)
        self.assertFalse(course.published)
        first, second = course.lessons.all()
        self.assertEqual(first.content, "Teacher edit")
        self.assertEqual(second.position, 2)
        self.assertEqual(self.client.get(f"/lessons/{first.pk}/").status_code, 404)
        self.client.post(f"/studio/lessons/{first.pk}/preview/")
        self.client.force_login(self.other)
        self.assertContains(self.client.get("/"), "Numbers")
        self.assertEqual(self.client.get(f"/lessons/{second.pk}/").status_code, 404)
        q = first.questions.get()
        self.assertEqual(submit_quiz(self.other, first.pk, {q.pk: q.choices.get(text="5").pk})["correct"], 1)

    def test_single_lesson_appends_without_replacing(self):
        self.course.lessons.create(position=4, title="Existing", content="Old", published=True)
        self.ai.return_value = "```json\n" + json.dumps(self.lesson) + "\n```"
        lesson = self.post("lesson", self.url).json()
        self.assertEqual(self.course.lessons.count(), 1)
        self.assertEqual(self.post("save", self.url, lessons=[lesson]).status_code, 200)
        self.assertFalse(self.course.lessons.get(position=5).published)
        self.assertTrue(self.course.lessons.get(position=4).published)
        self.ai.assert_called_once()

    def test_invalid_and_failed_generation(self):
        for raw in ["bad JSON", '{"topics":[]}', json.dumps(dict(self.lesson, questions=[]))]:
            self.ai.return_value = raw
            self.assertEqual(self.post("lesson", self.url).status_code, 502)
        self.ai.side_effect = DraftError("Timeout")
        self.assertEqual(self.post("outline").json()["error"], "Timeout")
        self.assertFalse(Lesson.objects.exists())

    def test_revalidate_before_writing(self):
        for change in [dict(key=True), dict(key=5), dict(choices=["a","A","b","c"])]:
            bad = dict(self.lesson, title="Other", questions=[dict(self.question, **change)])
            self.assertEqual(self.post("save", title="New", lessons=[self.lesson, bad]).status_code, 400)
        self.assertEqual(Course.objects.count(), 1)
        self.assertFalse(Question.objects.exists())
        self.assertEqual(self.post("outline", lesson_count=7).status_code, 400)
        self.ai.assert_not_called()

    def test_permissions(self):
        self.client.force_login(self.other)
        self.assertEqual(self.post("outline").status_code, 403)
        self.other.user_permissions.set(self.teacher.user_permissions.all())
        self.assertEqual(self.post("lesson", self.url).status_code, 404)
        self.assertEqual(self.post("save", self.url, lessons=[self.lesson]).status_code, 404)
        self.ai.assert_not_called()
