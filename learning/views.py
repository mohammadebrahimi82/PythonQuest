from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpResponseBadRequest
from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods
from courses.blanks import grade_blanks
from courses.question_types import GAP_KINDS, QuestionKind
from courses.services import get_lesson, list_lessons
from .models import Attempt
from .services import submit_quiz


@login_required
@require_http_methods(["GET", "POST"])
def home(request, lesson_id=None):
    if lesson_id is None:
        return render(request, "home.html", {"lessons": list_lessons()})
    lesson = get_lesson(lesson_id)
    if request.method == "POST":
        try:
            answers = {}
            for q in lesson["questions"]:
                values = request.POST.getlist(str(q["id"]))
                if q.get("kind") in GAP_KINDS:
                    answers[q["id"]] = ([v.strip() for v in values]
                                        if q["kind"] == QuestionKind.CODE_COMPLETION else values)
                else:
                    choice, = values
                    answers[q["id"]] = int(choice)
            request.session[f"result-{lesson_id}"] = submit_quiz(request.user, lesson_id, answers)
        except (KeyError, ValueError, ValidationError):
            return HttpResponseBadRequest("Please submit a valid choice for every question and blank.")
        return redirect("lesson", lesson_id=lesson_id)
    result = request.session.pop(f"result-{lesson_id}", None)
    latest = Attempt.objects.filter(learner=request.user, lesson_id=lesson_id).order_by("-pk").first()
    if result and latest and latest.pk == result["attempt_id"]:
        result["percent"] = round(100 * latest.correct / latest.total, 1)
        questions = {q["id"]: q for q in lesson["questions"]}
        for blank in latest.lesson.questions.filter(kind__in=GAP_KINDS):
            selected = latest.answers[str(blank.pk)]
            marks = grade_blanks(blank, selected)
            questions[blank.pk]["feedback"] = list(zip(selected, marks))
    return render(request, "home.html", {
        "lesson": lesson, "result": result, "review": latest})
