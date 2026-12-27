from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase

from courses.models import Course, Lesson
from courses.services import get_lesson
from learning.models import Attempt
from learning.services import submit_quiz
from tutor.chat import context_for
from tutor.models import Conversation


class BlanksTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.teacher = User.objects.create_superuser(username="owner")
        cls.student = User.objects.create_user(username="student")
        course = Course.objects.create(teacher=cls.teacher, title="Python")
        cls.lesson = Lesson.objects.create(course=course, title="Loops", position=1,
                                           content="Print 1 through 5.")
        cls.path = f"/studio/lessons/{cls.lesson.pk}/"
        cls.url = f"/lessons/{cls.lesson.pk}/"
        cls.data = dict(prompt="Complete the loop", bank="1\n6\nrange\n0",
                        sentence="for i in [[3]]([[1]], [[2]]):\n    print(i)",
                        explanation="Private solution")

    def setUp(self):
        self.client.force_login(self.teacher)

    def create(self, **changes):
        response = self.client.post(self.path + "blanks/new/", self.data | changes)
        self.assertRedirects(response, self.path + "quiz/")
        return self.lesson.questions.get(kind="FILL_BLANK")

    def publish(self):
        self.assertEqual(self.client.post(self.path + "preview/").status_code, 302)
        self.client.force_login(self.student)

    def test_edit_and_remove(self):
        q = self.create()
        url = self.path + f"blanks/{q.pk}/"
        self.assertContains(self.client.get(url), self.data["sentence"])
        self.client.post(url, self.data | {"sentence": "[[1,2]]"})
        q.refresh_from_db()
        self.assertEqual(q.spec["accepted"], [["1", "6"]])
        self.client.post(self.path + f"quiz/{q.pk}/remove/")
        self.assertFalse(self.lesson.questions.exists())

    def test_reject_invalid_keys(self):
        for sentence in ["none", "[[0]]", "[[5]]", "[[2,2]]", "[[1]] [[bad]]", "[[1]]"*21]:
            response = self.client.post(self.path + "blanks/new/", self.data | {"sentence": sentence})
            self.assertIn("sentence", response.context["form"].errors)
        self.assertFalse(self.lesson.questions.exists())

    def test_access_and_publish_lock(self):
        q = self.create()
        url = self.path + f"blanks/{q.pk}/"
        self.client.force_login(User.objects.create_superuser(username="other"))
        self.assertEqual(self.client.post(url, self.data).status_code, 404)
        self.client.force_login(self.teacher)
        self.publish()
        self.assertEqual(self.client.post(url, self.data).status_code, 403)
        self.client.force_login(self.teacher)
        self.assertEqual(self.client.post(url, self.data).status_code, 403)

    def test_partial_feedback_and_retry(self):
        q = self.create()
        self.publish()
        self.assertNotIn("accepted", get_lesson(self.lesson.pk)["questions"][0])
        self.assertNotContains(self.client.get(self.url), "Private solution")
        response = self.client.post(self.url, {str(q.pk): ["range", "0", "6"]}, follow=True)
        self.assertContains(response, "66.7%")
        self.assertContains(response, "Try again", count=1)
        result = submit_quiz(self.student, self.lesson.pk, {q.pk: ["range", "1", "6"]})
        self.assertEqual((result["correct"], result["total"], result["xp_added"]), (3, 3, 0))

    def test_reuse_alternatives_and_mixed_scoring(self):
        q = self.create(sentence="[[1,2]] + [[2]]")
        mc = self.lesson.questions.create(prompt="True?", explanation="Yes")
        right = mc.choices.create(text="True", correct=True)
        mc.choices.create(text="False")
        self.publish()
        result = submit_quiz(self.student, self.lesson.pk, {q.pk: ["6", "6"], mc.pk: right.pk})
        self.assertEqual((result["correct"], result["total"]), (3, 3))

    def test_malformed_answers_are_atomic(self):
        q = self.create()
        self.publish()
        for values in [[], ["range"], ["x", "1", "6"], ["range", "1", "6", "0"]]:
            self.assertEqual(self.client.post(self.url, {str(q.pk): values}).status_code, 400)
        with self.assertRaises(ValidationError):
            submit_quiz(self.student, self.lesson.pk, {q.pk: 1})
        self.assertFalse(Attempt.objects.exists())

    def test_tutor_hint_review_and_summary(self):
        q = self.create()
        self.publish()
        chat = Conversation(learner=self.student, lesson=self.lesson, question=q)
        hint = context_for(chat)
        self.assertNotIn("answer", hint)
        self.assertNotIn("explanation", hint)
        submit_quiz(self.student, self.lesson.pk, {q.pk: ["range", "0", "6"]})
        chat.attempt = Attempt.objects.get()
        self.assertEqual(context_for(chat)["blank_results"], [True, False, True])
        chat.question = None
        self.assertEqual(context_for(chat)["missed"], [q.prompt])
