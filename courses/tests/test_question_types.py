from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404
from django.test import TestCase

from courses.models import Course, Lesson, Question
from courses.services import get_lesson, publish_lesson
from learning.models import Attempt
from learning.services import submit_quiz


class QuestionTypes(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.teacher = User.objects.create_superuser(username="owner")
        cls.course = Course.objects.create(teacher=cls.teacher, title="Python", published=True)
        cls.lesson = Lesson.objects.create(course=cls.course, title="Loops",
                                           position=1, content="A short example.")

    def create(self, kind, spec):
        return self.lesson.questions.create(kind=kind, spec=spec, prompt="Complete the code",
                                            explanation="Teacher's solution")

    def test_multiple_choice_defaults_and_payload(self):
        q = self.lesson.questions.create(prompt="2+2?", explanation="Four")
        self.assertEqual((q.kind, q.spec), ("MCQ", {}))
        key = q.choices.create(text="4", correct=True)
        q.choices.create(text="5")
        publish_lesson(self.teacher, self.lesson.pk)
        self.assertEqual(set(get_lesson(self.lesson.pk)["questions"][0]), {"id", "prompt", "choices"})
        result = submit_quiz(self.teacher, self.lesson.pk, {q.pk: key.pk})
        self.assertEqual(result["correct"], 1)
        self.assertEqual(Attempt.objects.get().answers, {str(q.pk): key.pk})

    def test_multiple_blanks_distractors_and_repeated_options(self):
        spec = {"segments": ["for i in ", "(", ", ", "):\n    print(i)"],
                "options": ["range", "0", "1", "6"], "accepted": [["range"], ["1"], ["6"]]}
        q = self.create("FILL_BLANK", spec)
        q.refresh_from_db()
        self.assertEqual(q.spec, spec)
        self.create("FILL_BLANK", {"segments": ["", " x: ", " y:"],
                                   "options": ["if", "def"], "accepted": [["if"], ["if"]]})

    def test_code_completion_preserves_indentation_and_alternatives(self):
        spec = {"segments": ["while ", ":\n    i += ", ""],
                "accepted": [["i <= 10", "i < 11"], ["2"]]}
        q = self.create("CODE_COMPLETION", spec)
        q.refresh_from_db()
        self.assertEqual(q.spec, spec)

    def test_coding_cases_are_inert_data(self):
        spec = {"starter_code": "raise RuntimeError('never run')",
                "tests": [{"stdin": "2\n", "stdout": "4\n", "hidden": True}]}
        q = self.create("CODING", spec)
        q.refresh_from_db()
        self.assertEqual(q.spec, spec)

    def test_bad_specs_are_rejected(self):
        valid = {"segments": ["", ""], "accepted": [["def"]], "options": ["def", "if"]}
        for kind, spec in [
            ("UNKNOWN", {}), ("MCQ", valid), ("MCQ", []),
            ("FILL_BLANK", dict(valid, accepted=[["else"]])),
            ("FILL_BLANK", dict(valid, options=["def", "def"])),
            ("FILL_BLANK", dict(valid, segments=[""])),
            ("FILL_BLANK", dict(valid, accepted=[[]])),
            ("CODE_COMPLETION", valid),
            ("CODE_COMPLETION", {"segments": ["", ""], "accepted": ["def"]}),
            ("CODING", {"starter_code": "", "tests": []}),
            ("CODING", {"starter_code": "", "tests": [{"stdin": "", "stdout": 1}]}),
        ]:
            with self.subTest(kind=kind, spec=spec), self.assertRaises(ValidationError):
                self.create(kind, spec)
        self.assertFalse(Question.objects.exists())

    def test_database_rejects_unknown_kind(self):
        q = self.create("MCQ", {})
        with self.assertRaises(IntegrityError), transaction.atomic():
            Question.objects.filter(pk=q.pk).update(kind="UNKNOWN")

    def test_draft_only_coding_cannot_reach_old_editor_or_grader(self):
        q = self.create("CODING", {"starter_code": "", "tests": [
            {"stdin": "", "stdout": "", "hidden": True}]})
        self.client.force_login(self.teacher)
        page = self.client.get(f"/studio/lessons/{self.lesson.pk}/quiz/{q.pk}/")
        self.assertEqual(page.status_code, 404)
        with self.assertRaises(ValidationError):
            publish_lesson(self.teacher, self.lesson.pk)
        with self.assertRaises(Http404):
            get_lesson(self.lesson.pk)
        Lesson.objects.filter(pk=self.lesson.pk).update(published=True)
        with self.assertRaises(Http404):
            submit_quiz(self.teacher, self.lesson.pk, {q.pk: 1})
        self.assertFalse(Attempt.objects.exists())
