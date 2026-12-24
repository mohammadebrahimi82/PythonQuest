from io import StringIO
from django.contrib.auth.models import User
from django.core.management import call_command, CommandError
from django.test import TestCase
from courses.models import Course, Lesson


class Studio(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("create_teacher", "ada", stdout=StringIO())
        cls.teacher = User.objects.get(username="ada")
        cls.learner = User.objects.create_user("student")

    def setUp(self):
        self.client.force_login(self.teacher)

    def test_teacher_is_limited_and_existing_users_untouched(self):
        self.assertFalse(self.teacher.is_staff)
        self.assertTrue(self.teacher.has_perm("courses.change_lesson"))
        with self.assertRaises(CommandError):
            call_command("create_teacher", "student")
        self.assertFalse(self.learner.has_perm("courses.change_lesson"))
