import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from courses.models import Course


class DraftRecovery(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser(username="author"))
        self.spec = dict(topic="Loops", level=1, language="English", question_count=1,
                         kinds=["CODING"], title="Course", lesson_count=2, topics=["Intro", "Loops"])
        self.question = dict(kind="CODING", prompt="Double the number", explanation="Multiply by 2",
                             starter_code="", stdin_0="4", stdout_0="8", stdin_1="0", stdout_1="0")
        self.lesson = dict(title="Intro", content="Double", questions=[self.question])

    def post(self, action, **kwargs):
        return self.client.post("/studio/generate/", dict(self.spec, action=action, **kwargs),
                                content_type="application/json")

    @patch("ai_core.authoring.complete")
    def test_fix_missing_output_without_regenerating(self, provider):
        provider.return_value = json.dumps(dict(self.lesson, questions=[
            dict(self.question, stdin_2="3", stdout_2="")]))
        response = self.post("lesson", number=2)
        self.assertEqual(response.status_code, 200)
        second = response.json()
        lessons = [self.lesson, second]
        invalid = self.post("save", lessons=lessons)
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("Lesson 2, question 1", invalid.json()["error"])
        self.assertIn("Private test 2", invalid.json()["error"])
        self.assertFalse(Course.objects.exists())
        second["questions"][0]["stdout_2"] = "6"
        self.assertEqual(self.post("save", lessons=lessons).status_code, 200)
        self.assertEqual(Course.objects.get().lessons.count(), 2)
        provider.assert_called_once()

    def test_unused_third_test_and_zero_output(self):
        self.question.update(stdin_3="", stdout_3="")
        self.assertEqual(self.post("save", lesson_count=1, lessons=[self.lesson]).status_code, 200)
        course = Course.objects.get()
        self.assertFalse(course.published)
        tests = course.lessons.get().questions.get().spec["tests"]
        self.assertEqual(len(tests), 2)
        self.assertEqual(tests[1]["stdout"], "0")

    @patch("ai_core.authoring.complete")
    def test_two_print_challenges(self, provider):
        self.spec.update(topic="lerning how to print", lesson_count=1, topics=["Printing"],
                         question_count=2, kinds=["CODING", "CODING"])
        first = dict(kind="CODING", prompt="Print Hello", explanation="Use quotes",
                     starter_code=None, stdin_0=None, stdout_0="Hello", stdin_1="", stdout_1="Hello")
        second = dict(kind="CODING", prompt="Print zero", explanation="Print the digit",
                      stdin_0="", stdout_0=0)
        provider.return_value = json.dumps(dict(self.lesson, questions=[first, second]))
        response = self.post("lesson", number=1)
        self.assertEqual(response.status_code, 200, response.json())
        draft = response.json()
        self.assertFalse(Course.objects.exists())
        self.assertEqual(self.post("save", lessons=[draft]).status_code, 200)
        lesson = Course.objects.get().lessons.get()
        for q, expected in zip(lesson.questions.order_by("pk"), ["Hello", "0"], strict=True):
            self.assertEqual(q.spec["tests"], [dict(stdin="", stdout=expected, hidden=False)])
        provider.assert_called_once()

    @patch("ai_core.authoring.complete")
    def test_input_tasks_and_inconsistent_cases_still_rejected(self, provider):
        for change in [dict(stdin_1="", stdout_1=""),
                       dict(stdin_0="", stdin_1="", stdout_1="different"),
                       dict(stdout_0=["8"]), dict(kind="MCQ")]:
            q = dict(self.question, **change)
            provider.return_value = json.dumps(dict(self.lesson, questions=[q]))
            response = self.post("lesson", number=1)
            self.assertEqual(response.status_code, 502)
            self.assertIn("Question 1", response.json()["error"])
            self.assertEqual(self.post("save", lesson_count=1, lessons=[
                dict(self.lesson, questions=[q])]).status_code, 400)
        self.assertFalse(Course.objects.exists())

    @patch("ai_core.authoring.complete")
    def test_diagnostics_without_provider_data(self, provider):
        for raw, reason in [('{"secret":', "malformed JSON"),
                            (json.dumps(dict(self.lesson, questions=[])), "Expected 1"),
                            (json.dumps(dict(self.lesson, questions=[self.question] * 2)), "distinct")]:
            provider.return_value = raw
            if "distinct" in reason:
                self.spec.update(question_count=2, kinds=["CODING", "CODING"])
            response = self.post("lesson", number=1)
            self.assertEqual(response.status_code, 502)
            self.assertIn(reason, response.json()["error"])
            self.assertNotIn("secret", response.json()["error"])

    @patch("ai_core.questions.complete")
    def test_individual_print_question(self, provider):
        teacher = User.objects.get(username="author")
        course = Course.objects.create(teacher=teacher, title="Printing")
        lesson = course.lessons.create(title="Print", position=1, content="Use print()")
        provider.return_value = json.dumps(dict(kind="CODING", prompt="Print 42",
                                                explanation="Use print", stdin_0=None, stdout_0=42))
        response = self.client.post(f"/studio/lessons/{lesson.pk}/quiz/suggest/", {"kind": "CODING"})
        self.assertContains(response, "Review AI draft")
        self.assertEqual(response.context["form"].data["stdout_0"], "42")
        self.assertFalse(lesson.questions.exists())

    @patch("ai_core.authoring.complete")
    def test_input_print_missing_explanation(self, provider):
        course = Course.objects.create(teacher=User.objects.get(username="author"), title="Python")
        url = f"/studio/{course.pk}/generate/"
        spec = dict(topic="get input and print them", level=1, language="English",
                    question_count=2, kinds=["CODE_COMPLETION", "CODING"])
        first = dict(kind="CODE_COMPLETION", prompt="Read a line", template="s = [[?]]()",
                     keys="input", explanation="input reads one line.")
        second = dict(kind="CODING", prompt="Echo one line", stdin_0="one", stdout_0="one",
                      stdin_1="two", stdout_1="two")
        provider.return_value = json.dumps(dict(self.lesson, questions=[first, second]))

        def post(action, **fields):
            return self.client.post(url, dict(spec, action=action, **fields),
                                    content_type="application/json")

        response = post("lesson")
        self.assertEqual(response.status_code, 200, response.json())
        draft = response.json()
        self.assertEqual(draft["questions"][1]["explanation"], "")
        self.assertEqual(post("save", lessons=[draft]).status_code, 400)
        self.assertFalse(course.lessons.exists())
        draft["questions"][1]["explanation"] = "print displays the line read by input."
        self.assertEqual(post("save", lessons=[draft]).status_code, 200)
        a, b = course.lessons.get().questions.order_by("pk")
        self.assertEqual(a.explanation, first["explanation"])
        self.assertEqual(b.explanation, draft["questions"][1]["explanation"])
        self.assertEqual(b.spec["tests"][1]["stdout"], "two")
        provider.assert_called_once()

    @patch("ai_core.authoring.complete")
    def test_repair_multiple_formats_without_guessing_answers(self, provider):
        questions = [
            dict(kind="MCQ", prompt="Two plus two?", choices=["1", "2", "3", "4"], key=4),
            dict(kind="TRUE_FALSE", prompt="Zero is even.", answers=None),
            dict(kind="SHORT_TEXT", prompt="Type of 1?", answers="int", explanation="   "),
            dict(kind="FILL_BLANK", prompt="Choose two", sentence="[[1]]", bank=None),
            dict(kind="CODE_COMPLETION", prompt="Show x", template="[[?]](x)", keys=None),
            dict(self.question, explanation=None, stdin_2="5", stdout_2=""),
        ]
        self.spec.update(question_count=6, kinds=[q["kind"] for q in questions],
                         lesson_count=1, topics=["Basics"])
        provider.return_value = json.dumps(dict(self.lesson, questions=questions))
        response = self.post("lesson", number=1)
        self.assertEqual(response.status_code, 200, response.json())
        draft = response.json()
        self.assertEqual(draft["questions"][1]["answers"], "")
        self.assertTrue(all(not q["explanation"] for q in draft["questions"]))
        self.assertEqual(self.post("save", lessons=[draft]).status_code, 400)
        self.assertFalse(Course.objects.exists())
        for q in draft["questions"]:
            q["explanation"] = "Teacher reviewed this exercise."
        draft["questions"][1]["answers"] = "True"
        draft["questions"][3]["bank"] = "2\n3"
        draft["questions"][4]["keys"] = "print"
        draft["questions"][5]["stdout_2"] = "10"
        self.assertEqual(self.post("save", lessons=[draft]).status_code, 200)
        provider.assert_called_once()

    @patch("ai_core.questions.complete")
    def test_standalone_question_can_be_corrected(self, provider):
        course = Course.objects.create(teacher=User.objects.get(username="author"), title="Python")
        lesson = course.lessons.create(title="Print", content="Intro", position=1)
        for q in [dict(self.question, explanation=None),
                  dict(kind="MCQ", prompt="Two plus two?", choices=["1", "2", "3", "4"], key=4)]:
            provider.return_value = json.dumps(q)
            page = self.client.post(f"/studio/lessons/{lesson.pk}/quiz/suggest/", {"kind": q["kind"]})
            self.assertIn("explanation", page.context["form"].errors)
            self.assertFalse(lesson.questions.exists())
