import json
from unittest.mock import patch
from django.contrib.auth.models import User
from django.test import TestCase

from courses.models import Course
from courses.services import get_lesson
from learning.services import submit_quiz


def examples():
    return [
        dict(prompt="Two plus two?", choices=["1", "2", "3", "4"], key=4, explanation="Four"),
        dict(kind="FILL_BLANK", prompt="Select", bank="def\nif", sentence="[[1]] f(): pass", explanation="Function"),
        dict(kind="CODE_COMPLETION", prompt="Type", template="[[?]] x: pass", keys="if", explanation="Condition"),
        dict(kind="CODING", prompt="Double n", starter_code="n=int(input())", stdin_0="4", stdout_0="8",
             stdin_1="321", stdout_1="642", explanation="Times two")]


class ExerciseDrafts(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(username="author")
        self.client.force_login(self.user)
        self.course = Course.objects.create(title="Python", teacher=self.user)
        self.lesson = self.course.lessons.create(title="Intro", position=1, content="Python")
        self.path = f"/studio/lessons/{self.lesson.pk}/"
        self.spec = dict(topic="Basics", language="English", level=1, lesson_count=1,
                         question_count=4, kinds=["MCQ", "FILL_BLANK", "CODE_COMPLETION", "CODING"])
        self.raw = dict(title="Intro", content="Python", questions=examples())

    @patch("ai_core.questions.complete")
    def test_edit_before_saving(self, complete):
        for q, route in zip(examples()[1:], ["blanks", "complete", "program"]):
            complete.return_value = json.dumps(q)
            total = self.lesson.questions.count()
            page = self.client.post(self.path+"quiz/suggest/", {"kind": q["kind"]})
            self.assertContains(page, "Review AI draft")
            url = self.path + route + "/new/"
            self.assertContains(page, f'action="{url}"')
            self.assertEqual(self.lesson.questions.count(), total)
            self.client.post(url, dict(page.context["form"].data, prompt="Edited"))
            self.assertEqual(self.lesson.questions.get(kind=q["kind"]).prompt, "Edited")

    @patch("ai_core.questions.complete")
    def test_wrong_kind_and_bad_keys(self, complete):
        for q in [examples()[2], dict(examples()[1], sentence="[[9]]")]:
            complete.return_value = json.dumps(q)
            page = self.client.post(self.path+"quiz/suggest/", {"kind": "FILL_BLANK"})
            self.assertContains(page, "Generate question")
            self.assertFalse(self.lesson.questions.exists())

    @patch("ai_core.authoring.complete")
    def test_mixed_lesson_and_revalidation(self, complete):
        url = f"/studio/{self.course.pk}/generate/"
        def post(action, **fields):
            return self.client.post(url, dict(self.spec, action=action, **fields), content_type="application/json")
        complete.return_value = json.dumps(self.raw)
        draft = post("lesson").json()
        self.assertEqual(draft["questions"][-1]["stdout_1"], "642")
        draft["questions"][-1]["stdout_1"] = ""
        self.assertEqual(post("save", lessons=[draft]).status_code, 400)
        self.assertEqual(self.course.lessons.count(), 1)
        draft["questions"][-1]["stdout_1"] = "642"
        self.assertEqual(post("save", lessons=[draft]).status_code, 200)
        new = self.course.lessons.get(position=2)
        self.assertFalse(new.published)
        self.client.post(f"/studio/lessons/{new.pk}/preview/")
        self.assertNotIn("642", str(get_lesson(new.pk)))
        mc, bank, typed, code = new.questions.order_by("pk")
        result = submit_quiz(self.user, new.pk, {mc.pk: mc.choices.get(correct=True).pk,
            bank.pk: ["def"], typed.pk: ["if"], code.pk: "print(int(input())*2)"})
        self.assertEqual(result["correct"], 4)

    @patch("ai_core.authoring.complete")
    def test_review_duplicate_inputs_but_refuse_save(self, complete):
        self.raw["questions"][-1]["stdin_1"] = "4"
        complete.return_value = json.dumps(self.raw)
        response = self.client.post(f"/studio/{self.course.pk}/generate/", dict(self.spec, action="lesson"),
                                    content_type="application/json")
        self.assertEqual(response.status_code, 200)
        draft = response.json()
        self.assertIn("different input", draft["issues"]["3"])
        self.assertEqual(complete.call_count, 2)
        save = self.client.post(f"/studio/{self.course.pk}/generate/",
                                dict(self.spec, action="save", lessons=[draft]),
                                content_type="application/json")
        self.assertEqual(save.status_code, 400)
