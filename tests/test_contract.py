from io import StringIO
from unittest.mock import patch
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.exceptions import ValidationError, PermissionDenied
from django.http import Http404
from django.test import TestCase
from courses.models import Course, Lesson, Question
from courses.services import publish_lesson, list_lessons, get_lesson
from learning.services import submit_quiz
from learning.models import Completion, Attempt
from rewards.models import LessonAward
from tutor.services import explain


class Handoff(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.author = User.objects.get(username="demo-author")
        cls.user = User.objects.get(username="demo-learner")
        cls.lesson = Lesson.objects.get(position=1)
        cls.q = cls.lesson.questions.get()
        cls.answers = {cls.q.pk: cls.q.choices.get(correct=True).pk}

    def test_new_teacher_content_reaches_browser(self):
        course = Course.objects.create(teacher=self.author, title="New", published=True)
        lesson = Lesson.objects.create(course=course, title="Lists", position=7, content="a = [5]")
        q = Question.objects.create(lesson=lesson, prompt="len(a)?", explanation="One element")
        right = q.choices.create(text="1", correct=True)
        q.choices.create(text="0")
        self.client.force_login(self.user)
        url = f"/lessons/{lesson.pk}/"
        self.assertEqual(self.client.get(url).status_code, 404)
        publish_lesson(self.author, lesson.pk)
        self.assertContains(self.client.get("/"), "Lists")
        self.assertContains(self.client.get(url), "len(a)?")
        response = self.client.post(url, {str(q.pk): right.pk}, follow=True)
        self.assertContains(response, "Score 1/1 · +10 XP")
        self.assertEqual(Completion.objects.get().lesson, lesson)

    def test_seed_is_repeatable_and_drafts_hidden(self):
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(len(list_lessons()), 2)
        Course.objects.update(published=False)
        self.assertEqual(list_lessons(), [])
        with self.assertRaises(Http404):
            submit_quiz(self.user, self.lesson.pk, self.answers)

    def test_no_answer_leak(self):
        item = get_lesson(self.lesson.pk)["questions"][0]
        self.assertEqual(set(item), {"id", "prompt", "choices"})
        self.assertEqual(set(item["choices"][0]), {"id", "text"})

    def test_only_owner_can_publish(self):
        with self.assertRaises(PermissionDenied):
            publish_lesson(self.user, self.lesson.pk)

    def test_invalid_key(self):
        self.q.choices.update(correct=True)
        with self.assertRaises(ValidationError):
            publish_lesson(self.author, self.lesson.pk)

    def test_bad_answers_write_nothing(self):
        other = Question.objects.exclude(pk=self.q.pk).first().choices.first()
        for answers in [{}, {self.q.pk: other.pk}, {self.q.pk: True}]:
            with self.assertRaises(ValidationError):
                submit_quiz(self.user, self.lesson.pk, answers)
        self.assertFalse(Attempt.objects.exists())

    def test_retake(self):
        for xp in [10, 0]:
            self.assertEqual(submit_quiz(self.user, self.lesson.pk, self.answers)["xp_added"], xp)
        self.assertEqual(Attempt.objects.count(), 2)
        self.assertEqual(LessonAward.objects.count(), 1)

    def test_tutor_isolation(self):
        result = submit_quiz(self.user, self.lesson.pk, {self.q.pk: self.q.choices.get(correct=False).pk})
        ids = dict(attempt_id=result["attempt_id"], question_id=self.q.pk)
        self.assertEqual(explain(self.user, self.lesson.pk, **ids)["text"], self.q.explanation)
        with self.assertRaises(Http404):
            explain(self.author, self.lesson.pk, **ids)

    def test_atomic_rollback(self):
        with patch("learning.services.award_completion", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                submit_quiz(self.user, self.lesson.pk, self.answers)
        self.assertFalse(Completion.objects.exists())
        self.assertFalse(Attempt.objects.exists())

    def test_login_required(self):
        self.assertEqual(self.client.get("/").status_code, 302)
