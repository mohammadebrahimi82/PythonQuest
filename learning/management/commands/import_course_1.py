"""Install the bundled lessons without replacing teacher edits or learner history."""
import json

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from ai_core.authoring import items, question, text
from courses.ai_exercises import checked_form
from courses.forms import ProgramForm
from courses.models import Course, Question
from courses.question_types import DIRECT_KINDS, QuestionKind, validate_spec
from courses.services import publish_lesson

SOURCE = settings.BASE_DIR / "content" / "course_1.json"
TITLE = "Python Fundamentals"


def lesson_body(row):
    blocks = ["**Objective** " + text(row["objective"], 500, "objective"),
              text(row["explanation"], 4000, "explanation")]
    examples = row["examples"]
    if not isinstance(examples, list) or len(examples) not in (2, 3):
        raise ValueError("Supply two or three worked examples.")
    for example in examples:
        blocks.extend(["### " + text(example["title"], 120, "example title"),
                       "```python\n" + text(example["code"], 2000, "example") + "\n```",
                       "**Expected output**",
                       "```\n" + text(example["output"], 1024, "example output") + "\n```"])
    for key, heading in (("mistake", "Common mistake"), ("application", "In practice"),
                         ("summary", "Remember")):
        blocks.extend(["### " + heading, text(row[key], 1000, key)])
    return "\n\n".join(blocks)


def exercise(raw):
    kind = QuestionKind(raw["kind"])
    choices = []
    if kind == QuestionKind.MCQ:
        data = question(raw)
        choices = [(label, i == data["key"]) for i, label in enumerate(data["choices"], 1)]
        spec = {}
    elif kind == QuestionKind.CODING:
        # The first exercise has no input, so only one distinct case is possible.
        tests = raw["tests"]
        validate_spec(kind, {"starter_code": raw["starter_code"], "tests": tests})
        if len(tests) > 4 or (len(tests) == 1 and tests[0]["stdin"]):
            raise ValueError("Check the number of programming tests.")
        fields = {f"{key}_{i}": case[key] for i, case in enumerate(tests)
                  for key in ("stdin", "stdout")}
        form = ProgramForm({**raw, **fields}, question=Question(kind=kind))
        if not form.is_valid():
            raise ValueError(form.errors.as_text())
        data = form.cleaned_data
        spec = data["spec"]
        if spec["tests"] != tests:
            raise ValueError("Use one public example followed by private tests.")
    else:
        data = checked_form(question(raw, kind)).cleaned_data
        spec = {"answers": data["answers"]} if kind in DIRECT_KINDS else data["spec"]
    return (dict(kind=kind, prompt=data["prompt"], explanation=data["explanation"],
                 spec=spec), choices)


def read_source():
    """Return the parsed course file. utf-8-sig also accepts files saved with a BOM."""
    try:
        return json.loads(SOURCE.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise CommandError(f"Course file not found: {SOURCE}. Check that you are on a branch "
                           "that contains content/course_1.json and rebuild the web image.") from None
    except UnicodeDecodeError:
        raise CommandError(f"{SOURCE} is not UTF-8 text. Save it again as UTF-8.") from None
    except json.JSONDecodeError as exc:
        raise CommandError(f"{SOURCE} is not valid JSON at line {exc.lineno}, "
                           f"column {exc.colno}: {exc.msg}.") from None


def read_course():
    course = read_source()
    if course["title"] != TITLE:
        raise ValueError("Unexpected course title.")
    lessons = []
    for pos, row in enumerate(items(course["lessons"], 6, "lessons"), 1):
        level = row["difficulty"]
        if type(level) is not int or level not in (1, 2, 3):
            raise ValueError("Invalid difficulty.")
        fields = dict(title=text(row["title"], 120, "title"), position=pos,
                      difficulty=level, content=lesson_body(row))
        quiz = items(row["questions"], 6 if pos <= 5 else 1, "questions")
        lessons.append((fields, [exercise(q) for q in quiz]))
    return lessons


def snapshot(course):
    """Compare only authored fields. Publication is a separate, one-way operation."""
    lessons = []
    for lesson in course.lessons.select_for_update().order_by("position"):
        quiz = []
        for q in lesson.questions.order_by("pk"):
            choices = list(q.choices.order_by("pk").values_list("text", "correct"))
            quiz.append((dict(kind=q.kind, prompt=q.prompt, explanation=q.explanation,
                              spec=q.spec), choices))
        lessons.append((dict(title=lesson.title, position=lesson.position,
                             difficulty=lesson.difficulty, content=lesson.content), quiz))
    return lessons


class Command(BaseCommand):
    help = "Import Python Fundamentals as drafts. Use --publish after reviewing the course."

    def add_arguments(self, parser):
        parser.add_argument("--teacher", required=True)
        parser.add_argument("--publish", action="store_true")
        parser.add_argument("--if-missing", action="store_true",
                            help=f"Do nothing when any course named {TITLE} already exists.")

    def handle(self, *args, **options):
        if options["if_missing"] and Course.objects.filter(title=TITLE).exists():
            self.stdout.write(f"{TITLE} already exists. Nothing was changed.")
            return
        try:
            lessons = read_course()
            self.install(options["teacher"], lessons, options["publish"])
        except (OSError, ValueError, TypeError, KeyError, ValidationError) as exc:
            raise CommandError(f"Invalid Course 1 data: {exc}") from exc

    @transaction.atomic
    def install(self, username, lessons, publish):
        teacher = get_user_model().objects.select_for_update().filter(
            username=username, is_active=True).first()
        if not teacher or not teacher.has_perm("courses.change_lesson"):
            raise CommandError("Specify an active teacher with lesson editing permission.")
        matches = list(Course.objects.select_for_update().filter(teacher=teacher, title=TITLE))
        if matches:
            if len(matches) != 1 or snapshot(matches[0]) != lessons:
                raise CommandError("Conflicting course or edits found. No changes were made.")
            course = matches[0]
        else:
            course = Course.objects.create(teacher=teacher, title=TITLE)
            for fields, quiz in lessons:
                lesson = course.lessons.create(**fields)
                for attrs, choices in quiz:
                    q = lesson.questions.create(**attrs)
                    for label, correct in choices:
                        q.choices.create(text=label, correct=correct)
        if publish:
            for pk in course.lessons.filter(published=False).values_list("pk", flat=True):
                publish_lesson(teacher, pk)
            if not course.published:
                course.published = True
                course.save(update_fields=["published"])
        count = course.lessons.filter(published=True).count() if course.published else 0
        self.stdout.write(f"{TITLE} (ID {course.pk}) · {count}/6 lessons published.")