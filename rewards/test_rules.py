"""Pure rule tests. These run without a database: python -m unittest rewards.test_rules"""
from datetime import date, timedelta
from unittest import TestCase

from . import rules

DAY = date(2027, 3, 10)


def ago(*offsets):
    return [DAY - timedelta(days=n) for n in offsets]


class LevelRules(TestCase):
    def test_boundaries(self):
        for xp, level, into in [(0, 1, 0), (29, 1, 29), (30, 2, 0), (59, 2, 29), (60, 3, 0)]:
            with self.subTest(xp=xp):
                result = rules.level_progress(xp)
                self.assertEqual((result["level"], result["level_xp"]), (level, into))


class StreakRules(TestCase):
    def test_no_activity(self):
        self.assertEqual(rules.streaks([], DAY), (0, 0))

    def test_today_and_repeats_on_the_same_day(self):
        self.assertEqual(rules.streaks(ago(0, 0, 0), DAY), (1, 1))

    def test_alive_until_a_full_day_is_missed(self):
        self.assertEqual(rules.streaks(ago(1, 2, 3), DAY), (3, 3))
        self.assertEqual(rules.streaks(ago(2, 3, 4), DAY), (0, 3))

    def test_missed_day_restarts_and_keeps_best(self):
        self.assertEqual(rules.streaks(ago(0, 1, 3, 4, 5, 6), DAY), (2, 4))

    def test_month_and_year_boundaries(self):
        days = [date(2026, 12, 31), date(2027, 1, 1)]
        self.assertEqual(rules.streaks(days, date(2027, 1, 1)), (2, 2))
        leap = [date(2028, 2, 28), date(2028, 2, 29), date(2028, 3, 1)]
        self.assertEqual(rules.streaks(leap, date(2028, 3, 1)), (3, 3))

    def test_future_dates_are_ignored(self):
        self.assertEqual(rules.streaks([DAY + timedelta(days=1)], DAY), (0, 0))


class BadgeRules(TestCase):
    def earned(self, *args):
        return {b["code"] for b in rules.badges(*args) if b["earned"]}

    def test_thresholds(self):
        self.assertEqual(self.earned(0, False, 0), set())
        self.assertEqual(self.earned(1, False, 2), {"first_lesson"})
        self.assertEqual(self.earned(4, True, 3), {"first_lesson", "perfect_score", "streak_3"})
        self.assertEqual(len(self.earned(5, True, 7)), len(rules.BADGES))

    def test_only_new_rewards_are_announced(self):
        before = {"level": 1, "badges": rules.badges(2, False, 1)}
        after = {"level": 2, "badges": rules.badges(3, True, 1)}
        self.assertEqual(rules.new_rewards(before, after),
                         {"level_up": 2, "new_badges": ["Flawless"]})
        self.assertEqual(rules.new_rewards(after, after), {"level_up": None, "new_badges": []})
