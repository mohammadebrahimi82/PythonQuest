"""A lesson made in the teacher studio forms shows up in the learner's progress."""
from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from courses.models import Course


class StudioToDashboardTests(TestCase):
    def test_published_form_lesson_is_completed_and_saved(self):
        call_command("create_teacher", "handoff-teacher", stdout=StringIO())
        self.client.force_login(User.objects.get(username="handoff-teacher"))
        self.client.post("/studio/new/", {"title": "Handoff course"})
        course = Course.objects.get()
        self.client.post(f"/studio/{course.pk}/lessons/new/", {
            "title": "Lengths", "difficulty": 1, "position": 1, "content": "## Length"})
        lesson = course.lessons.get()
        studio = f"/studio/lessons/{lesson.pk}/"
        self.client.post(studio + "quiz/new/", {
            "prompt": "len([5])?", "option_1": "1", "option_2": "5", "key": 1,
            "explanation": "There is one item."})
        self.client.post(studio + "preview/")
        question = lesson.questions.get()

        learner = User.objects.create_user("handoff-learner")
        self.client.force_login(learner)
        self.assertContains(self.client.get("/"), "0 of 1 lesson completed")
        answer = {str(question.pk): question.choices.get(correct=True).pk}
        self.assertContains(self.client.post(f"/lessons/{lesson.pk}/", answer, follow=True),
                            "Score 1/1 · +10 XP")
        self.client.logout()
        self.client.force_login(learner)
        page = self.client.get("/")
        self.assertContains(page, "1 of 1 lesson completed")
        self.assertEqual(page.context["rewards"]["xp"], 10)
