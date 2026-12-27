from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase

from courses.models import Course, Lesson
from courses.services import get_lesson
from learning.models import Attempt
from learning.runner import execute
from learning.services import submit_quiz
from tutor.chat import context_for
from tutor.models import Conversation


class RuntimeTests(SimpleTestCase):
    def test_stdin_math_and_isolated_globals(self):
        self.assertEqual(execute("import math\nx = int(input())\nprint(math.sqrt(x))", "49"),
                         (True, "7.0\n"))
        self.assertEqual(execute("print('x' in globals())"), (True, "False\n"))

    def test_syntax_and_runtime_errors(self):
        self.assertIn("SyntaxError", execute("for x")[1])
        self.assertIn("ZeroDivisionError", execute("print(1/0)")[1])

    def test_limits_and_recovery(self):
        self.assertIn("Execution limit", execute("while True: pass")[1])
        self.assertIn("Output limit", execute("print('x'*5000)")[1])
        self.assertFalse(execute("print('x' * 100000000)")[0])
        self.assertFalse(execute("print(open('lesson.txt').read())")[0])
        self.assertEqual(execute("print('ready')"), (True, "ready\n"))


class ProgramTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser(username="teacher")
        self.student = User.objects.create_user(username="learner")
        course = Course.objects.create(teacher=self.owner, title="Learn Python")
        self.lesson = Lesson.objects.create(course=course, title="Multiply", position=1,
                                            content="Try it.")
        self.path = f"/studio/lessons/{self.lesson.pk}/"
        self.url = f"/lessons/{self.lesson.pk}/"
        self.data = dict(prompt="Triple it", starter_code="n=int(input())", explanation="Multiply by 3",
                         stdin_0="2", stdout_0="6", stdin_1="-321", stdout_1="-963")
        self.client.force_login(self.owner)

    def create(self):
        self.assertRedirects(self.client.post(self.path + "program/new/", self.data),
                             self.path + "quiz/")
        return self.lesson.questions.get()

    def publish(self):
        q = self.create()
        self.assertEqual(self.client.post(self.path + "preview/").status_code, 302)
        self.client.force_login(self.student)
        return q

    def test_editor_and_invalid_tests(self):
        for invalid in [{"stdin_1": "2"}, {"stdout_0": ""}, {"stdout_1": ""}]:
            response = self.client.post(self.path + "program/new/", self.data | invalid)
            self.assertTrue(response.context["form"].errors)
        q = self.create()
        url = self.path + f"program/{q.pk}/"
        self.assertContains(self.client.get(url), "-963")
        self.client.post(url, self.data | {"prompt": "Times three"})
        q.refresh_from_db()
        self.assertEqual(q.prompt, "Times three")
        self.client.force_login(User.objects.create_superuser(username="other"))
        self.assertEqual(self.client.post(url, self.data).status_code, 404)

    def test_run_is_authenticated_rate_limited_and_ungraded(self):
        self.client.logout()
        url = "/python/run/"
        self.assertEqual(self.client.post(url).status_code, 302)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(url).status_code, 405)
        key = f"python-run-{self.student.pk}"
        cache.delete(key)
        self.addCleanup(cache.delete, key)
        response = self.client.post(url, {"source": "print(input())", "stdin": "<tag>"})
        self.assertEqual(response.json(), {"ok": True, "output": "<tag>\n"})
        self.assertEqual(self.client.post(url, {"source": "x"*8001}).status_code, 400)
        cache.set(key, 30)
        self.assertEqual(self.client.post(url, {"source": "pass"}).status_code, 429)
        self.assertFalse(Attempt.objects.exists())

    def test_private_tests_grading_tutor_and_retry(self):
        q = self.publish()
        self.assertNotIn("-321", str(get_lesson(self.lesson.pk)))
        self.assertNotContains(self.client.get(self.url), "-963")
        r = self.client.post(self.url, {str(q.pk): "print(6)"}, follow=True)
        self.assertContains(r, "Score 0/1")
        self.assertContains(r, "1/2 tests passed")
        self.assertNotContains(r, "-321")
        chat = Conversation(learner=self.student, lesson=self.lesson, question=q,
                            attempt=Attempt.objects.get())
        self.assertNotIn("-963", str(context_for(chat)))
        self.assertFalse(context_for(chat)["correct"])
        r = self.client.post(self.url, {str(q.pk): "print(int(input())*3)"}, follow=True)
        self.assertContains(r, "Score 1/1")
        self.assertContains(r, "+0 XP")
        self.assertContains(r, "2/2 tests passed")

    def test_reject_client_scores(self):
        q = self.publish()
        for value in [{"passed": 2}, "", "a"*8001, 1]:
            with self.assertRaises(ValidationError):
                submit_quiz(self.student, self.lesson.pk, {q.pk: value})
        self.assertFalse(Attempt.objects.exists())

    def test_all_four_types_together(self):
        program = self.create()
        mc = self.lesson.questions.create(prompt="1 + 1?", explanation="Two")
        choice = mc.choices.create(text="2", correct=True)
        mc.choices.create(text="3")
        blank = self.lesson.questions.create(kind="FILL_BLANK", prompt="Select", explanation="if",
            spec={"segments": ["", " x:"], "accepted": [["if"]], "options": ["if", "def"]})
        typed = self.lesson.questions.create(kind="CODE_COMPLETION", prompt="Type", explanation="def",
            spec={"segments": ["", " f(): return ", ""], "accepted": [["def"], ["2"]]})
        self.client.post(self.path + "preview/")
        self.client.force_login(self.student)
        response = self.client.post(self.url, {
            str(mc.pk): str(choice.pk), str(blank.pk): ["if"], str(typed.pk): ["def", "3"],
            str(program.pk): "print(int(input())*3)"}, follow=True)
        self.assertContains(response, "Score 4/5")
        self.assertContains(response, "2/2 tests passed")
        chat = Conversation(learner=self.student, lesson=self.lesson, attempt=Attempt.objects.get())
        self.assertEqual(context_for(chat)["missed"], ["Type"])
