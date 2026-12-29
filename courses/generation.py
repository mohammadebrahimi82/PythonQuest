import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.db.models import Max
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from ai_core import authoring as ai
from ai_core.client import DraftError
from .ai_exercises import checked_form
from .models import Course, Lesson


def count(n, maximum):
    if type(n) is not int or not 1 <= n <= maximum:
        raise ValueError("Invalid lesson or question count.")
    return n


@transaction.atomic
def save_drafts(user, course, data, spec):
    raw = ai.items(data["lessons"], spec["lesson_count"], "lessons")
    lessons = [ai.lesson(item, spec["question_count"], spec["kinds"]) for item in raw]
    ai.distinct([item["title"] for item in lessons], "lesson titles")
    if course:
        course = get_object_or_404(Course.objects.select_for_update(), pk=course.pk, teacher=user)
    else:
        course = Course.objects.create(teacher=user, title=ai.text(data["title"], 120, "course title"))
    last = course.lessons.aggregate(last=Max("position"))["last"] or 0
    if last + len(lessons) > 2147483647:
        raise ValueError("No position available. Reorder the draft lessons first.")
    for position, item in enumerate(lessons, last + 1):
        lesson = Lesson.objects.create(course=course, position=position, title=item["title"],
                                       content=item["content"], difficulty=spec["level"])
        for number, q in enumerate(item["questions"], 1):
            if "kind" in q:
                try:
                    checked_form(q, lesson).save()
                except ValueError as exc:
                    raise ValueError(f"Lesson {position-last}, question {number} · {exc}") from exc
                continue
            question = lesson.questions.create(prompt=q["prompt"], explanation=q["explanation"])
            for index, label in enumerate(q["choices"], 1):
                question.choices.create(text=label, correct=index == q["key"])
    return course


@login_required
@permission_required("courses.change_lesson", raise_exception=True)
@require_http_methods(["GET", "POST"])
def generate(request, pk=None):
    course = get_object_or_404(Course, pk=pk, teacher=request.user) if pk else None
    if request.method == "GET":
        return render(request, "courses/generate.html", {"course": course})
    try:
        data = json.loads(request.body)
        action = data["action"]
        spec = {"topic": ai.text(data["topic"], 800, "topic"),
                "level": count(data["level"], 3),
                "language": ai.text(data["language"], 32, "language"),
                "lesson_count": 1 if course else count(data["lesson_count"], 6),
                "question_count": count(data["question_count"], 6)}
        spec["kinds"] = ai.items(data.get("kinds", ["MCQ"] * spec["question_count"]),
                                 spec["question_count"], "question formats")
        if any(k not in ("MCQ", *ai.FIELDS) for k in spec["kinds"]):
            raise ValueError("Unknown question format.")
        if spec["language"] not in ("English", "Persian"):
            raise ValueError("Choose English or Persian.")
        if action == "save":
            saved = save_drafts(request.user, course, data, spec)
            messages.success(request, "AI drafts saved privately. Check each quiz before publication.")
            return JsonResponse({"url": reverse("studio:course", args=[saved.pk])})
        spec["level"] = ["beginner", "intermediate", "advanced"][spec["level"] - 1]
        if action == "outline" and not course:
            return JsonResponse(ai.generate("outline", spec))
        if action == "lesson":
            if course:
                spec["course"] = course.title
            else:
                spec.update(ai.outline(data, spec["lesson_count"]))
                spec["lesson_number"] = count(data["number"], spec["lesson_count"])
                spec["lesson_title"] = spec["topics"][spec["lesson_number"] - 1]
            result = ai.generate("lesson", spec)
            try:
                for number, q in enumerate(result["questions"], 1):
                    if "kind" in q:
                        checked_form(q, review=True)
            except ValueError as exc:
                raise DraftError(f"Question {number} · {exc}") from exc
            if not course:
                result["title"] = spec["lesson_title"]
            return JsonResponse(result)
    except DraftError as exc:
        return JsonResponse({"error": str(exc)}, status=502)
    except (KeyError, TypeError, IndexError, ValueError, RecursionError) as exc:
        reason = str(exc) if type(exc) is ValueError else "Invalid draft. Check all fields."
        return JsonResponse({"error": reason}, status=400)
    return JsonResponse({"error": "Unknown action."}, status=400)
