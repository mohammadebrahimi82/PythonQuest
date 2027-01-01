"""US-02: saved progress and previous scores for newly published lessons."""
from django.contrib.auth.models import Permission, User
from django.test import TestCase

from courses.models import Course
from courses.services import publish_lesson


class ProgressTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.teacher = User.objects.create_user("progress-teacher")
        cls.teacher.user_permissions.add(Permission.objects.get(
            content_type__app_label="courses", codename="change_lesson"))
        cls.first = User.objects.create_user("first-learner")
        cls.second = User.objects.create_user("second-learner")
        cls.course = Course.objects.create(teacher=cls.teacher, title="Fresh course", published=True)

    def new_lesson(self, position, title, publish=True):
        lesson = self.course.lessons.create(title=title, position=position, content="a = [5]")
        question = lesson.questions.create(prompt="len(a)?", explanation="One element.")
        right = question.choices.create(text="1", correct=True)
        wrong = question.choices.create(text="0")
        if publish:
            publish_lesson(self.teacher, lesson.pk)
        return (f"/lessons/{lesson.pk}/", {str(question.pk): right.pk},
                {str(question.pk): wrong.pk})

    def dashboard(self, learner):
        self.client.force_login(learner)
        return self.client.get("/")

    def test_new_lesson_is_tracked_separately_for_each_learner(self):
        url, right, wrong = self.new_lesson(1, "Lists", publish=False)
        self.assertEqual(self.dashboard(self.first).context["courses"], [])

        publish_lesson(self.teacher, self.course.lessons.get().pk)
        item = self.dashboard(self.first).context["courses"][0]["lessons"][0]
        self.assertEqual((item["completed"], item["attempts"], item["last"]), (False, 0, None))

        first = self.client.post(url, right, follow=True)
        self.assertContains(first, "Score 1/1 · +10 XP")
        self.assertContains(first, "New badge: First steps")
        retry = self.client.post(url, wrong, follow=True)
        self.assertContains(retry, "Score 0/1 · +0 XP")
        self.assertNotContains(retry, "New badge")
        self.assertContains(retry, "2 attempts · best 1/1")

        page = self.dashboard(self.second)
        course = page.context["courses"][0]
        self.assertEqual((course["completed"], course["total"]), (0, 1))
        self.assertEqual(course["lessons"][0]["attempts"], 0)
        self.assertEqual(page.context["rewards"]["xp"], 0)
        self.assertNotContains(self.client.get(url), "Previous scores")

        self.assertContains(self.client.post(url, wrong, follow=True), "Score 0/1 · +10 XP")

        page = self.dashboard(self.first)
        item = page.context["courses"][0]["lessons"][0]
        self.assertEqual(item["attempts"], 2)
        self.assertEqual((item["last"]["correct"], item["best"]["correct"]), (0, 1))
        self.assertEqual(page.context["rewards"]["xp"], 10)

    def test_progress_returns_after_sign_out_and_a_later_publication(self):
        url, right, _ = self.new_lesson(1, "Lists")
        self.client.force_login(self.first)
        self.client.post(url, right)
        self.client.post("/accounts/logout/")

        later_url, _, _ = self.new_lesson(2, "Tuples")
        page = self.dashboard(self.first)
        course = page.context["courses"][0]
        self.assertEqual((course["completed"], course["total"]), (1, 2))
        self.assertEqual(course["next"]["title"], "Tuples")
        self.assertContains(page, "1 of 2 lessons completed")
        self.assertContains(page, f'href="{later_url}"')
        self.assertContains(self.client.get(url), "Previous scores · 1 attempt")

    def test_history_shows_ten_newest_scores(self):
        url, right, wrong = self.new_lesson(1, "Lists")
        self.client.force_login(self.first)
        self.client.post(url, right)
        for _ in range(11):
            self.client.post(url, wrong)
        history = self.client.get(url).context["history"]
        self.assertEqual((history["count"], len(history["recent"])), (12, 10))
        self.assertEqual(history["best"]["correct"], 1)
        self.assertEqual({row["correct"] for row in history["recent"]}, {0})

    def test_unpublished_course_is_hidden_but_xp_remains(self):
        url, right, _ = self.new_lesson(1, "Lists")
        self.client.force_login(self.first)
        self.client.post(url, right)
        Course.objects.filter(pk=self.course.pk).update(published=False)
        page = self.client.get("/")
        self.assertEqual(page.context["courses"], [])
        self.assertEqual(page.context["rewards"]["xp"], 10)
        self.assertEqual(self.client.get(url).status_code, 404)
