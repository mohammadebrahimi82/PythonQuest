import json
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from courses.models import Course


class SuggestionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("create_teacher", "ada", stdout=StringIO())
        cls.teacher = User.objects.get(username="ada")
        course = Course.objects.create(teacher=cls.teacher, title="Numbers")
        cls.lesson = course.lessons.create(title="Addition", content="print(2+3)", position=1)
        cls.url = f"/studio/lessons/{cls.lesson.pk}/quiz/"
        cls.draft = {"prompt": "Output?", "choices": ["2", "3", "5", "23"], "key": 3,
                     "explanation": "Two plus three equals five."}

    def setUp(self):
        self.client.force_login(self.teacher)

    @patch.dict("os.environ", AI_CHAT_URL="https://provider.example/v1/chat/completions",
                AI_MODEL="test-model", AI_API_KEY="test-placeholder")
    @patch("ai_core.questions.HTTPSConnection")
    def test_http_contract_review_save_publish(self, connect):
        api = connect.return_value
        response = api.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({"choices": [
            {"message": {"content": json.dumps(self.draft)}}]}).encode()
        page = self.client.post(self.url + "suggest/", {"focus": "Test addition"})
        self.assertContains(page, "Review AI question")
        self.assertNotContains(page, "test-placeholder")
        self.assertContains(page, f'action="{self.url}new/"')
        payload = json.loads(api.request.call_args.args[2])
        self.assertEqual(payload["model"], "test-model")
        context = json.loads(payload["messages"][1]["content"])
        self.assertEqual(context["focus"], "Test addition")
        self.assertEqual(context["content"], "print(2+3)")
        self.assertFalse(self.lesson.questions.exists())
        form = page.context["form"]
        self.assertEqual(form["key"].value(), 3)
        self.client.post(self.url + "new/", dict(form.initial, prompt="Edited question"))
        question = self.lesson.questions.get()
        self.assertEqual(question.choices.get(correct=True).text, "5")
        self.client.post(f"/studio/lessons/{self.lesson.pk}/preview/")
        self.client.force_login(User.objects.create_user("reader"))
        self.assertContains(self.client.get(f"/lessons/{self.lesson.pk}/"), "Edited question")

    @patch("ai_core.questions.complete")
    def test_bad_output_and_timeout(self, complete):
        for change in [dict(key=0), dict(key=True), dict(choices=["a", "A", "B", "C"])]:
            complete.return_value = json.dumps(dict(self.draft, **change))
            self.assertContains(self.client.post(self.url + "suggest/"), "valid four-choice")
        complete.side_effect = TimeoutError
        self.assertContains(self.client.post(self.url + "suggest/"), "write the question manually")
        self.assertFalse(self.lesson.questions.exists())

    @patch.dict("os.environ", AI_API_KEY="")
    def test_unconfigured(self):
        self.assertContains(self.client.post(self.url + "suggest/"), "AI is not configured")

    @patch("ai_core.questions.complete")
    def test_reject_other_actors_and_published_lessons(self, complete):
        other = User.objects.create_user("other")
        self.client.force_login(other)
        self.assertEqual(self.client.post(self.url + "suggest/").status_code, 403)
        other.user_permissions.set(self.teacher.user_permissions.all())
        self.assertEqual(self.client.post(self.url + "suggest/").status_code, 404)
        self.client.force_login(self.teacher)
        self.lesson.published = True
        self.lesson.save()
        self.assertEqual(self.client.post(self.url + "suggest/").status_code, 403)
        complete.assert_not_called()
