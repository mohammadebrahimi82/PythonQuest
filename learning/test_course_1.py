import json
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command, CommandError
from django.test import TestCase

from courses.models import Choice, Course, Lesson, Question
from courses.services import get_lesson, list_lessons
from .management.commands.import_course_1 import SOURCE
from rewards.models import LessonAward
from .models import Attempt, Completion
from .runner import execute
from .services import submit_quiz


BOSS = """n = int(input())
low = high = total = int(input())
even = int(total % 2 == 0)
for i in range(n - 1):
    x = int(input())
    if x < low:
        low = x
    if x > high:
        high = x
    total += x
    if x % 2 == 0:
        even += 1
print(high)
print(low)
print(total)
print(even)"""

# Integers denote one-based choice positions, independent of the imported keys.
SOLUTIONS = [
    [2, "True", 3, ["print", '"Start"'], ["print"], 'print("Hello, World!")'],
    [4, "False", "float", ["12", '"Ada"'], ["int"], "print(int(input()) + 1)"],
    [1, 4, "False", ["//", "%"], ["%"],
     "a = int(input())\nb = int(input())\nprint(a*b)\nprint(2*(a+b))"],
    [3, "True", ["if", "else"], [">="],
     'print("Odd" if int(input()) % 2 else "Even")',
     "print(max(int(input()), int(input()), int(input())))"],
    [1, ["2", "6"], ["continue", "break"], [">"],
     "for i in range(1, int(input())+1):\n    print(i)",
     "print(sum(range(1, int(input())+1)))"],
    [BOSS],
]


class CourseOneTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("create_teacher", "teacher1", stdout=StringIO())
        cls.learner = User.objects.create_user("student")

    def install(self, publish=False, teacher="teacher1"):
        call_command("import_course_1", teacher=teacher, publish=publish, stdout=StringIO())

    def test_drafts_repeat_publish_and_index(self):
        self.install()
        self.assertEqual(list_lessons(), [])
        ids = list(Question.objects.order_by("pk").values_list("pk", flat=True))
        self.assertEqual(len(ids), 31)
        self.install()
        self.install(True)
        self.install()
        self.assertEqual(Course.objects.count(), 1)
        self.assertEqual(list(Question.objects.order_by("pk").values_list("pk", flat=True)), ids)
        self.assertEqual([l["position"] for l in list_lessons()], list(range(1, 7)))
        self.client.force_login(self.learner)
        index = self.client.get("/")
        self.assertContains(index, "Python Fundamentals", count=1)
        self.assertContains(index, "Number Analyzer")
        for row in list_lessons():
            for q in get_lesson(row["id"])["questions"]:
                self.assertTrue({"spec", "explanation", "answers"}.isdisjoint(q))
                if q.get("kind") == "CODING":
                    self.assertEqual(len(q["examples"]), 1)
                    self.assertFalse(q["examples"][0]["hidden"])

    def test_repeat_import_keeps_ids_and_two_learners_history(self):
        self.install(True)
        second = User.objects.create_user("second-student")
        row = list_lessons()[0]
        quiz = get_lesson(row["id"])["questions"]
        answers = {q["id"]: q["choices"][answer - 1]["id"] if isinstance(answer, int) else answer
                   for q, answer in zip(quiz, SOLUTIONS[0], strict=True)}
        for learner in (self.learner, second):
            submit_quiz(learner, row["id"], answers)

        def saved():
            return [list(model.objects.order_by("pk").values())
                    for model in (Course, Lesson, Question, Choice, Attempt, Completion, LessonAward)]

        before = saved()
        self.install()
        self.install(True)
        self.assertEqual(saved(), before)
        self.assertEqual(LessonAward.objects.count(), 2)

    def test_conflict_preserves_edits(self):
        self.install()
        q = Question.objects.last()
        q.prompt = "Teacher edit"
        q.save()
        with self.assertRaisesMessage(CommandError, "Conflicting"):
            self.install(True)
        q.refresh_from_db()
        self.assertEqual(q.prompt, "Teacher edit")
        self.assertFalse(Course.objects.get().published)

    def test_reject_unauthorized_and_invalid_material(self):
        with self.assertRaises(CommandError):
            self.install(teacher="student")
        data = json.loads(SOURCE.read_text(encoding="utf8"))
        data["lessons"][-1]["questions"][0]["tests"][-1]["stdout"] = ""
        with patch("learning.management.commands.import_course_1.SOURCE") as source:
            source.read_text.return_value = json.dumps(data)
            with self.assertRaises(CommandError):
                self.install(True)
        self.assertFalse(Course.objects.exists())

    def test_worked_examples_in_sandbox(self):
        for row in json.loads(SOURCE.read_text(encoding="utf8"))["lessons"]:
            self.assertTrue(100 <= len(row["explanation"].split()) <= 200)
            for example in row["examples"]:
                with self.subTest(example=example["title"]):
                    self.assertEqual(execute(example["code"]), (True, example["output"] + "\n"))

    def test_solve_all_exercises_and_retry_after_import(self):
        self.install(True)
        for row, solutions in zip(list_lessons(), SOLUTIONS, strict=True):
            quiz = get_lesson(row["id"])["questions"]
            answers = {}
            for q, answer in zip(quiz, solutions, strict=True):
                if isinstance(answer, int):
                    answer = q["choices"][answer - 1]["id"]
                answers[q["id"]] = answer
            result = submit_quiz(self.learner, row["id"], answers)
            self.assertEqual(result["correct"], result["total"], row["title"])
        self.install(True)
        self.assertEqual(Attempt.objects.count(), 6)
        retry = submit_quiz(self.learner, row["id"], answers)
        self.assertEqual(retry["xp_added"], 0)
        wrong = submit_quiz(self.learner, row["id"], {q["id"]: "print(8, 2, 24, 3, sep='\\n')"})
        self.assertEqual(wrong["correct"], 0)
