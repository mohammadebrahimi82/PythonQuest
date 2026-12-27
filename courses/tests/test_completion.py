from django.contrib.auth.models import User
from django.test import TestCase

from courses.models import Course, Lesson
from courses.services import get_lesson
from learning.models import Attempt
from tutor.chat import context_for
from tutor.models import Conversation


class CompletionTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_superuser(username="owner")
        course = Course.objects.create(teacher=self.teacher, title="Python")
        self.lesson = Lesson.objects.create(course=course, title="Functions", position=1,
                                            content="Make a function.")
        self.studio = f"/studio/lessons/{self.lesson.pk}/"
        self.url = f"/lessons/{self.lesson.pk}/"
        self.data = dict(prompt="Double x", template="[[?]] double(x):\n    return x * [[?]]",
                         keys="def\n2 | 1 + 1", explanation="Private answer")
        self.client.force_login(self.teacher)

    def make(self):
        self.assertRedirects(self.client.post(self.studio + "complete/new/", self.data),
                             self.studio + "quiz/")
        return self.lesson.questions.get()

    def test_editor_and_lock(self):
        q = self.make()
        edit = self.studio + f"complete/{q.pk}/"
        self.assertContains(self.client.get(edit), self.data["template"])
        self.assertEqual(self.client.get(self.studio + f"quiz/{q.pk}/").status_code, 404)
        self.client.post(edit, self.data | {"keys": "def\n2"})
        q.refresh_from_db()
        self.assertEqual(q.spec["accepted"], [["def"], ["2"]])
        self.assertContains(self.client.get(self.studio + "preview/"), "Code blank", count=2)
        self.client.post(self.studio + "preview/")
        self.assertEqual(self.client.post(edit, self.data).status_code, 403)

    def test_unusable_keys(self):
        for keys in ["def", "def\n2 | 2", "def\n" + "a"*241, "def\n\n2"]:
            r = self.client.post(self.studio + "complete/new/", self.data | {"keys": keys})
            self.assertTrue(r.context["form"].errors)
        self.assertFalse(self.lesson.questions.exists())

    def test_grading_and_tutor(self):
        q = self.make()
        self.client.post(self.studio + "preview/")
        user = User.objects.create_user(username="student")
        self.client.force_login(user)
        self.assertEqual(set(get_lesson(self.lesson.pk)["questions"][0]),
                         {"id", "kind", "prompt", "segments"})
        for values in [["def"], ["def", " "], ["def", "a"*241]]:
            self.assertEqual(self.client.post(self.url, {str(q.pk): values}).status_code, 400)
        self.assertFalse(Attempt.objects.exists())
        r = self.client.post(self.url, {str(q.pk): ["Def", "1 + 1"]}, follow=True)
        self.assertContains(r, "Score 1/2")
        chat = Conversation(learner=user, lesson=self.lesson, question=q)
        self.assertNotIn("answer", context_for(chat))
        chat.attempt = Attempt.objects.get()
        self.assertEqual(context_for(chat)["blank_results"], [False, True])
        r = self.client.post(self.url, {str(q.pk): [" def ", "2"]}, follow=True)
        self.assertContains(r, "Score 2/2")
