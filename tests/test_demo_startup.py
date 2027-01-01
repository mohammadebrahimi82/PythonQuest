from io import StringIO
from runpy import run_path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from courses.models import Course
from learning.services import submit_quiz
from rewards.models import LessonAward


class DemoStartupTests(TestCase):
    def launch(self):
        # Exercise the launcher's actual seed/import sequence on the test DB.
        output = StringIO()

        def manage(argv, **kwargs):
            if argv[2] not in ("migrate", "runserver"):
                call_command(*argv[2:], stdout=output)

        with patch("subprocess.run", side_effect=manage):
            run_path(str(settings.BASE_DIR / "start.py"))
        return output.getvalue()

    def test_clean_start_and_restart_with_progress(self):
        self.assertIn("demo-learner password:", self.launch())
        teacher = User.objects.get(username="demo-author")
        self.assertFalse(teacher.has_usable_password())
        self.assertTrue(teacher.has_perm("courses.change_lesson"))
        learner = User.objects.get(username="demo-learner")
        course = Course.objects.get(title="Python Fundamentals", teacher=teacher)
        self.assertEqual(course.lessons.filter(published=True).count(), 6)
        lesson = Course.objects.get(title="Python basics").lessons.get(position=1)
        q = lesson.questions.get()
        submit_quiz(learner, lesson.pk, {q.pk: q.choices.get(correct=True).pk})
        self.assertNotIn("password:", self.launch())
        self.assertEqual(User.objects.get(pk=learner.pk).password, learner.password)
        self.assertEqual(Course.objects.count(), 2)
        self.assertEqual(LessonAward.objects.get().xp, 10)

    def test_existing_teacher_and_course_unchanged(self):
        call_command("create_teacher", "teacher1", stdout=StringIO())
        teacher = User.objects.get(username="teacher1")
        original = Course.objects.create(teacher=teacher, title="Python Fundamentals")
        self.launch()
        self.assertEqual(Course.objects.get(title=original.title).pk, original.pk)
        self.assertFalse(original.lessons.exists())
        self.assertEqual(User.objects.get(pk=teacher.pk).password, teacher.password)

    def test_registered_learner_is_never_promoted_by_seed(self):
        learner = User.objects.create_user("demo-author")
        call_command("seed_demo", stdout=StringIO(), stderr=StringIO())
        self.assertFalse(User.objects.get(pk=learner.pk).has_perm("courses.change_lesson"))
        self.assertFalse(Course.objects.filter(teacher=learner).exists())
