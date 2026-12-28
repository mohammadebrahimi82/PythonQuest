import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from courses.models import Course
from courses.services import get_lesson
from courses.tests.test_ai_exercises import examples
from learning.models import Attempt
from tutor.chat import context_for
from tutor.models import Conversation


class DirectQuestions(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser(username="teacher")
        self.user = User.objects.create_user(username="student")
        self.course = Course.objects.create(title="Python", teacher=self.owner)
        self.lesson = self.course.lessons.create(title="Basics", position=1, content="Introduction")
        self.studio = f"/studio/lessons/{self.lesson.pk}/"
        self.page = f"/lessons/{self.lesson.pk}/"
        self.client.force_login(self.owner)
        self.boolean = dict(kind="TRUE_FALSE", prompt="Lists are immutable.", answers="False",
                            explanation="Lists support changes.")
        self.short = dict(kind="SHORT_TEXT", prompt="Name a Python loop.", answers="for\nwhile",
                          explanation="Both repeat steps.")

    def create(self):
        for route, data in [("boolean", self.boolean), ("short", self.short)]:
            self.assertRedirects(self.client.post(self.studio + route + "/new/", data),
                                 self.studio + "quiz/")
        return self.lesson.questions.order_by("pk")

    def publish(self):
        a, b = self.create()
        self.assertEqual(self.client.post(self.studio+"preview/").status_code, 302)
        self.client.force_login(self.user)
        return a, b

    def test_edit_access_and_lock(self):
        a, b = self.create()
        url = self.studio+f"short/{b.pk}/"
        self.assertContains(self.client.get(url), "for\nwhile")
        self.assertEqual(self.client.get(self.studio+f"boolean/{b.pk}/").status_code, 404)
        self.client.post(url, self.short | {"answers": "while"})
        b.refresh_from_db()
        self.assertEqual(b.spec["answers"], ["while"])
        self.client.force_login(User.objects.create_superuser(username="other"))
        self.assertEqual(self.client.post(url, self.short).status_code, 404)
        self.client.force_login(self.owner)
        self.client.post(self.studio+"preview/")
        self.assertEqual(self.client.post(url, self.short).status_code, 403)

    def test_bad_keys(self):
        for route, value in [("boolean","yes"), ("short","x\nx"), ("short","x"*241),
                             ("short","a\n\nb"), ("short","  ")]:
            r = self.client.post(self.studio+route+"/new/", self.short | {"answers": value})
            self.assertIn("answers", r.context["form"].errors)
        self.assertFalse(self.lesson.questions.exists())

    def test_grading_retry_and_tutor(self):
        a, b = self.publish()
        public = get_lesson(self.lesson.pk)
        for q in public["questions"]:
            self.assertEqual(set(q), {"id","kind","prompt"})
        chat = Conversation(learner=self.user, lesson=self.lesson, question=b)
        self.assertNotIn("answer", context_for(chat))
        r = self.client.post(self.page, {str(a.pk):"False",str(b.pk):"While"}, follow=True)
        self.assertContains(r, "Score 1/2")
        self.assertContains(r, "Try again")
        chat.attempt = Attempt.objects.get()
        self.assertFalse(context_for(chat)["correct"])
        chat.question = None
        self.assertEqual(context_for(chat)["missed"], [b.prompt])
        for answer in ["for","  while "]:
            r = self.client.post(self.page, {str(a.pk):"False",str(b.pk):answer}, follow=True)
            self.assertContains(r, "Score 2/2")
            self.assertContains(r, "+0 XP")

    def test_invalid_submissions(self):
        a,b = self.publish()
        for x,y in [("Yes","while"), ("True"," "), ("False",["for","while"]), ("False","x"*241)]:
            self.assertEqual(self.client.post(self.page,{str(a.pk):x,str(b.pk):y}).status_code,400)
        self.assertFalse(Attempt.objects.exists())

    @patch("ai_core.questions.complete")
    def test_suggestions(self, complete):
        for q,route in [(self.boolean,"boolean"),(self.short,"short")]:
            complete.return_value = json.dumps(q)
            page = self.client.post(self.studio+"quiz/suggest/", {"kind": q["kind"]})
            self.assertContains(page, self.studio+route+"/new/")
            self.assertContains(page, "Review AI draft")
        self.assertFalse(self.lesson.questions.exists())

    @patch("ai_core.authoring.complete")
    def test_six_formats(self, complete):
        qs = examples() + [self.boolean, self.short]
        complete.return_value = json.dumps(dict(title="Review",content="Practice",questions=qs))
        url = f"/studio/{self.course.pk}/generate/"
        spec = dict(topic="Basics", language="English", level=1, question_count=6,
                    kinds=[q.get("kind","MCQ") for q in qs])
        draft = self.client.post(url, dict(spec, action="lesson"), content_type="application/json").json()
        response = self.client.post(url, dict(spec, action="save",lessons=[draft]), content_type="application/json")
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.course.lessons.get(position=2).questions.count(),6)
