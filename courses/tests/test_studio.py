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

    def test_dashboard_and_course_ownership(self):
        self.assertContains(self.client.get("/studio/"), "New course")
        self.client.post("/studio/new/", {"title": "First", "teacher": self.learner.pk})
        course = Course.objects.get()
        self.assertEqual(course.teacher, self.teacher)
        self.assertFalse(course.published)
        url = f"/studio/{course.pk}/"
        self.assertContains(self.client.get(url), "First")
        self.client.post(url + "edit/", {"title": "Second"})
        self.assertContains(self.client.get("/studio/"), "Second")
        call_command("create_teacher", "other", stdout=StringIO())
        self.client.force_login(User.objects.get(username="other"))
        self.assertNotContains(self.client.get("/studio/"), "Second")
        self.assertEqual(self.client.post(url + "edit/", {"title": "Taken"}).status_code, 404)
        self.client.force_login(self.learner)
        self.assertEqual(self.client.get("/studio/").status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get("/studio/").status_code, 302)

    def make_lesson(self):
        self.course = Course.objects.create(teacher=self.teacher, title="Python")
        self.data = dict(title="Lists", position=1, difficulty=1, content="## Lists")
        self.new = f"/studio/{self.course.pk}/lessons/new/"
        self.client.post(self.new, self.data)
        self.lesson = Lesson.objects.get()
        self.url = f"/studio/lessons/{self.lesson.pk}/"

    def test_lesson_edit_and_position(self):
        self.make_lesson()
        self.assertContains(self.client.post(self.new, self.data), "position is taken")
        self.client.post(self.url + "edit/", dict(self.data, title="Numbers"))
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, "Numbers")
        self.assertFalse(self.lesson.published)
        Lesson.objects.update(published=True)
        self.assertEqual(self.client.post(self.url + "edit/", self.data).status_code, 403)

    def test_rendering(self):
        from courses.templatetags.lesson_text import lesson_text
        html = lesson_text("## Hello\n<script>alert(1)</script>\n<img onerror=x>\n"
                           "```python\nprint('<script>')\n```")
        self.assertIn("<h2>Hello</h2>", html)
        self.assertIn("highlight", html)
        self.assertNotIn("<script>", html)
        self.assertNotIn("onerror", html)

    question = dict(prompt="Length of [5]?", option_1="1", option_2="5", key=1,
                    explanation="Only one item.")

    def test_quiz_edit_and_removal(self):
        self.make_lesson()
        new = self.url + "quiz/new/"
        for invalid in [dict(option_1="5"), dict(key=4), dict(key=""), dict(explanation="")]:
            self.assertEqual(self.client.post(new, dict(self.question, **invalid)).status_code, 200)
        self.assertFalse(self.lesson.questions.exists())
        self.client.post(new, self.question)
        q = self.lesson.questions.get()
        edit = self.url + f"quiz/{q.pk}/"
        self.assertContains(self.client.get(edit), "Only one item.")
        self.client.post(edit, dict(self.question, option_1="2", option_2="1", key=2))
        self.assertEqual(q.choices.get(correct=True).text, "1")
        self.assertContains(self.client.get(edit + "remove/"), "Confirm removal")
        self.client.post(edit + "remove/")
        self.assertFalse(self.lesson.questions.exists())
