import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from courses.models import Course


class DraftRecovery(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser(username="author"))
        self.spec = dict(auto_repair=False, topic="Loops", level=1, language="English", question_count=1,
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
            self.assertEqual(response.status_code, 200)
            self.assertIn("0", response.json()["issues"])
            self.assertEqual(self.post("save", lesson_count=1, lessons=[
                dict(self.lesson, questions=[q])]).status_code, 400)
        self.assertFalse(Course.objects.exists())

    @patch("ai_core.authoring.complete")
    def test_diagnostics_without_provider_data(self, provider):
        provider.return_value = '{"secret":'
        response = self.post("lesson", number=1)
        self.assertEqual(response.status_code, 502)
        self.assertIn("malformed JSON", response.json()["error"])
        self.assertNotIn("secret", response.json()["error"])
        provider.return_value = json.dumps(dict(self.lesson, questions=[]))
        self.assertIn("0", self.post("lesson", number=1).json()["issues"])
        self.spec.update(question_count=2, kinds=["CODING", "CODING"])
        provider.return_value = json.dumps(dict(self.lesson, questions=[self.question] * 2))
        self.assertIn("distinct", self.post("lesson", number=1).json()["issues"]["1"])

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
        spec = dict(auto_repair=False, topic="get input and print them", level=1, language="English",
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

    @patch("ai_core.authoring.complete")
    def test_repair_only_broken_questions_in_one_request(self, provider):
        self.spec.update(kinds=["CODE_COMPLETION", "CODING", "MCQ"], question_count=3)
        first = dict(kind="CODE_COMPLETION", prompt="Read", template="x = [[?]]()",
                     keys="input", explanation="read a string")
        bad = dict(self.question, stdin_1="", stdout_1="")
        fixed = dict(prompt="Output of print(2)?", choices=["1", "2", "3", "4"],
                     key=2, explanation="prints 2")
        provider.side_effect = [
            json.dumps(dict(self.lesson, questions=[first, bad, dict(fixed, key=9)])),
            json.dumps(dict(questions=[self.question, fixed]))]
        draft = self.post("lesson", number=1, auto_repair=True).json()
        self.assertEqual(draft["repaired"], [2, 3])
        self.assertEqual(draft["issues"], {})
        self.assertEqual(draft["questions"][0], first)
        payload = json.loads(provider.call_args.args[0][1]["content"])
        self.assertEqual([t["kind"] for t in payload["tasks"]], ["CODING", "MCQ"])
        self.assertEqual(self.post("save", lessons=[draft], lesson_count=1).status_code, 200)
        self.assertEqual(provider.call_count, 2)

    @patch("ai_core.authoring.complete")
    def test_failed_repair_keeps_data_and_manual_save(self, provider):
        from ai_core.client import DraftError
        bad = dict(self.question, stdin_1="", stdout_1="")
        provider.side_effect = [json.dumps(dict(self.lesson, questions=[bad])), DraftError("timeout")]
        draft = self.post("lesson", number=1, auto_repair=True).json()
        self.assertTrue(draft["repair_failed"])
        self.assertIn("private test", draft["issues"]["0"])
        self.assertEqual(draft["questions"][0]["stdout_0"], "8")
        draft["issues"] = {}
        self.assertEqual(self.post("save", lesson_count=1, lessons=[draft]).status_code, 400)
        draft["questions"][0].update(stdin_1="-5", stdout_1="-10")
        self.assertEqual(self.post("check", lesson=draft).json()["issues"], {})
        self.assertEqual(self.post("save", lesson_count=1, lessons=[draft]).status_code, 200)
        self.assertEqual(provider.call_count, 2)

    @patch("ai_core.authoring.complete")
    def test_regeneration_and_deletion(self, provider):
        self.spec.update(kinds=["MCQ", "CODING"], question_count=2)
        item = dict(self.lesson, removed=[0])
        self.assertEqual(self.post("regenerate", number=2, lesson=item).status_code, 400)
        provider.assert_not_called()
        provider.return_value = json.dumps(dict(self.question, prompt="Triple", stdin_1="4"))
        self.assertEqual(self.post("regenerate", number=1, lesson=item).status_code, 502)
        provider.return_value = json.dumps(dict(self.question, prompt="Double x"))
        result = self.post("regenerate", number=1, lesson=item).json()
        self.assertEqual(result["question"]["prompt"], "Double x")
        self.assertEqual(provider.call_count, 2)
        self.assertFalse(Course.objects.exists())
        for removed in [[0, 1], [True], [0, 0], [2], []]:
            self.assertEqual(self.post("save", lesson_count=1, lessons=[
                dict(item, removed=removed)]).status_code, 400)
        item["questions"] = [result["question"]]
        self.assertEqual(self.post("save", lesson_count=1, lessons=[item]).status_code, 200)
        self.assertEqual(Course.objects.get().lessons.get().questions.get().kind, "CODING")

    @patch("ai_core.authoring.complete")
    def test_malformed_questions_are_editable_and_never_auto_saved(self, provider):
        self.spec.update(kinds=["MCQ", "FILL_BLANK", "CODE_COMPLETION"], question_count=3)
        provider.side_effect = [json.dumps(dict(self.lesson, questions=[
            dict(prompt="Choose", choices=["a", "A"], key=True, explanation="why"),
            dict(kind="FILL_BLANK", prompt="Fill", bank="a\nb", sentence="[[9]]", explanation="why"),
            dict(kind="CODE_COMPLETION", prompt="Type", template="[[?]]", keys="a\nb", explanation="why")])),
            "invalid JSON"]
        draft = self.post("lesson", number=1, auto_repair=True).json()
        self.assertEqual(len(draft["questions"][0]["choices"]), 4)
        self.assertIsNone(draft["questions"][0]["key"])
        self.assertEqual(len(draft["issues"]), 3)
        self.assertEqual(provider.call_count, 2)
        self.assertEqual(self.post("save", lesson_count=1, lessons=[draft]).status_code, 400)
        self.assertFalse(Course.objects.exists())

    @patch("ai_core.authoring.complete")
    def test_missing_first_question_preserves_second(self, provider):
        self.spec.update(kinds=["SHORT_TEXT", "CODING"], question_count=2)
        provider.return_value = json.dumps(self.lesson)
        draft = self.post("lesson", number=1).json()
        self.assertEqual(list(draft["issues"]), ["0"])
        self.assertEqual(draft["questions"][1]["prompt"], self.question["prompt"])
        provider.assert_called_once()

    @patch("ai_core.authoring.complete")
    def test_repair_cannot_drop_input_requirement(self, provider):
        bad = dict(self.question, stdin_1="", stdout_1="")
        provider.side_effect = [json.dumps(dict(self.lesson, questions=[bad])),
                                json.dumps(dict(bad, stdin_0=""))]
        draft = self.post("lesson", number=1, auto_repair=True).json()
        self.assertEqual(draft["questions"][0]["stdin_0"], "4")
        self.assertTrue(draft["repair_failed"])
        self.assertEqual(provider.call_count, 2)
