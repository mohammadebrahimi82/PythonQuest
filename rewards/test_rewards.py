from datetime import datetime, timedelta, timezone as dt_timezone

from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from courses.models import Course
from learning.models import Attempt
from learning.services import submit_quiz
from .models import LessonAward
from .services import reward_summary


def utc(day, hour=12, minute=0):
    return datetime(2027, 3, day, hour, minute, tzinfo=dt_timezone.utc)


class RewardSummaryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        teacher = User.objects.create_user("reward-teacher")
        cls.learner = User.objects.create_user("reward-learner")
        cls.other = User.objects.create_user("reward-other")
        course = Course.objects.create(teacher=teacher, title="Rewards course", published=True)
        cls.quizzes = []
        for position in range(1, 6):
            lesson = course.lessons.create(title=f"Lesson {position}", position=position,
                                           content="x = 1", published=True)
            question = lesson.questions.create(prompt="x?", explanation="It is one.")
            right = question.choices.create(text="1", correct=True)
            wrong = question.choices.create(text="2")
            cls.quizzes.append((lesson.pk, question.pk, right.pk, wrong.pk))

    def submit(self, index=0, *, right=True, at=None, learner=None):
        lesson, question, good, bad = self.quizzes[index]
        result = submit_quiz(learner or self.learner, lesson, {question: good if right else bad})
        if at:  # submitted_at uses auto_now_add, so set test times afterwards.
            Attempt.objects.filter(pk=result["attempt_id"]).update(submitted_at=at)
        return result

    def summary(self, now, learner=None):
        return reward_summary(learner or self.learner, now=now)

    def earned(self, summary):
        return {badge["code"] for badge in summary["badges"] if badge["earned"]}

    def test_new_learner_starts_empty(self):
        summary = self.summary(utc(1))
        self.assertEqual((summary["xp"], summary["level"], summary["streak"]), (0, 1, 0))
        self.assertFalse(summary["active_today"])
        self.assertEqual(self.earned(summary), set())

    def test_repeats_add_no_xp(self):
        for _ in range(3):
            self.submit(at=utc(1))
        self.assertEqual(self.summary(utc(1))["xp"], 10)
        self.assertEqual(LessonAward.objects.count(), 1)

    def test_levels_and_lesson_badges(self):
        for index in range(3):
            self.submit(index, right=False, at=utc(1))
        summary = self.summary(utc(1))
        self.assertEqual((summary["xp"], summary["level"]), (30, 2))
        self.assertEqual(self.earned(summary), {"first_lesson"})
        self.submit(3, at=utc(1))
        self.submit(4, at=utc(1))
        self.assertEqual(self.earned(self.summary(utc(1))),
                         {"first_lesson", "five_lessons", "perfect_score"})

    def test_day_boundary_in_utc(self):
        self.submit(at=utc(1, 23, 59))
        self.submit(at=utc(2, 0, 1))
        self.assertEqual(self.summary(utc(2, 1))["streak"], 2)

    def test_day_boundary_follows_the_configured_time_zone(self):
        self.submit(at=utc(1, 20, 29))  # 23:59 in Tehran
        self.submit(at=utc(1, 20, 31))  # 00:01 the next day in Tehran
        self.assertEqual(self.summary(utc(1, 21))["streak"], 1)
        with override_settings(TIME_ZONE="Asia/Tehran"):
            self.assertEqual(self.summary(utc(1, 21))["streak"], 2)

    def test_missed_days_reset_current_streak_but_keep_badge(self):
        for day in (1, 2, 3):
            self.submit(at=utc(day))
        alive = self.summary(utc(4))
        self.assertEqual((alive["streak"], alive["active_today"]), (3, False))
        lost = self.summary(utc(5))
        self.assertEqual((lost["streak"], lost["best_streak"]), (0, 3))
        self.assertIn("streak_3", self.earned(lost))
        self.submit(at=utc(5))
        self.assertEqual(self.summary(utc(5))["streak"], 1)

    def test_seven_days(self):
        for day in range(1, 8):
            self.submit(at=utc(day))
        self.assertIn("streak_7", self.earned(self.summary(utc(7) + timedelta(hours=1))))

    def test_learners_are_separate(self):
        self.submit(at=utc(1))
        other = self.summary(utc(1), learner=self.other)
        self.assertEqual((other["xp"], other["streak"]), (0, 0))
        self.assertEqual(self.earned(other), set())
