"""Public reads use explicit fields so the learner never receives an answer key."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from .models import Lesson, Question
from .question_types import DIRECT_KINDS, GAP_KINDS, QuestionKind, validate_spec


def visible():
    unsupported = Question.objects.exclude(kind__in=[QuestionKind.MCQ, *GAP_KINDS, *DIRECT_KINDS, QuestionKind.CODING]).values("lesson_id")
    return Lesson.objects.filter(published=True, course__published=True).exclude(pk__in=unsupported)


def list_lessons():
    return list(visible().values("id", "course_id", "title", "position"))


def lesson_index():
    return visible().values("id", "course_id", "course__title", "title", "position")


def public_question(q):
    result = {"id": q.pk, "prompt": q.prompt}
    if q.kind in GAP_KINDS:
        result.update(kind=q.kind, segments=q.spec["segments"])
        if q.kind == QuestionKind.FILL_BLANK:
            result["options"] = q.spec["options"]
    elif q.kind in DIRECT_KINDS:
        result["kind"] = q.kind
    elif q.kind == QuestionKind.CODING:
        result.update(kind=q.kind, starter_code=q.spec["starter_code"],
                      examples=[c for c in q.spec["tests"] if not c["hidden"]])
    elif q.kind == QuestionKind.MCQ:
        result["choices"] = list(q.choices.order_by("id").values("id", "text"))
    else:
        raise ValidationError("Unsupported question format.")
    return result


def get_lesson(lesson_id):
    lesson = get_object_or_404(visible(), pk=lesson_id)
    return {
        "id": lesson.pk, "course_id": lesson.course_id, "title": lesson.title,
        "content": lesson.content, "difficulty": lesson.difficulty,
        "questions": [public_question(q) for q in lesson.questions.order_by("id")],
    }


@transaction.atomic
def publish_lesson(teacher, lesson_id):
    lesson = Lesson.objects.select_for_update().get(pk=lesson_id)
    if teacher.pk != lesson.course.teacher_id or not teacher.has_perm("courses.change_lesson"):
        raise PermissionDenied
    if not lesson.content.strip() or not lesson.title.strip() or not lesson.questions.exists():
        raise ValidationError("A lesson needs a title, content and quiz.")
    for q in lesson.questions.all():
        if q.kind in (*GAP_KINDS, *DIRECT_KINDS):
            validate_spec(q.kind, q.spec)
            if not q.prompt.strip() or not q.explanation.strip() or q.choices.exists():
                raise ValidationError("Check the question, answers and explanation.")
            continue
        if q.kind == QuestionKind.CODING:
            validate_spec(q.kind, q.spec)
            tests = q.spec["tests"]
            if (not q.prompt.strip() or not q.explanation.strip() or q.choices.exists()
                    or len(tests) > 4 or tests[0]["hidden"] or len(q.spec["starter_code"]) > 8000
                    or any(len(t["stdin"]) > 1024 or len(t["stdout"]) > 1024
                           or not t["stdout"].strip() for t in tests)):
                raise ValidationError("Supply a public example and up to three private tests.")
            continue
        if q.kind != QuestionKind.MCQ:
            raise ValidationError("This quiz contains a draft-only question format.")
        choices = list(q.choices.all())
        labels = {c.text.strip().casefold() for c in choices}
        if (not q.prompt.strip() or not q.explanation.strip() or len(choices) < 2
                or "" in labels or len(labels) != len(choices)
                or sum(c.correct for c in choices) != 1):
            raise ValidationError("Check the prompt, explanation, options and single answer key.")
    lesson.published = True
    lesson.save(update_fields=["published"])
