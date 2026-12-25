from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpResponseBadRequest
from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods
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
            answers = {q["id"]: int(request.POST[str(q["id"])]) for q in lesson["questions"]}
            request.session[f"result-{lesson_id}"] = submit_quiz(request.user, lesson_id, answers)
        except (KeyError, ValueError, ValidationError):
            return HttpResponseBadRequest("Please submit one valid choice for every question.")
        return redirect("lesson", lesson_id=lesson_id)
    result = request.session.pop(f"result-{lesson_id}", None)
    latest = Attempt.objects.filter(learner=request.user, lesson_id=lesson_id).order_by("-pk").first()
    return render(request, "home.html", {
        "lesson": lesson, "result": result, "review": latest})
