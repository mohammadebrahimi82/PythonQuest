from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.core.cache import cache
from .runner import execute
from .debug import receipt
from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods
from courses.blanks import grade_blanks
from courses.question_types import DIRECT_KINDS, GAP_KINDS, QuestionKind, grade_direct
from courses.services import get_lesson
from rewards.rules import new_rewards
from rewards.services import reward_summary
from .models import Attempt
from .progress import course_progress, lesson_history
from .services import submit_quiz


@login_required
@require_http_methods(["GET", "POST"])
def home(request, lesson_id=None):
    if lesson_id is None:
        return render(request, "home.html", {
            "courses": course_progress(request.user), "rewards": reward_summary(request.user)})
    lesson = get_lesson(lesson_id)
    if request.method == "POST":
        try:
            if (any(q.get("kind") == QuestionKind.CODING for q in lesson["questions"])
                    and over_limit(f"python-submit-{request.user.pk}", 15)):
                return HttpResponse("Please wait a minute before submitting again.", status=429)
            answers = {}
            for q in lesson["questions"]:
                values = request.POST.getlist(str(q["id"]))
                if q.get("kind") in GAP_KINDS:
                    answers[q["id"]] = ([v.strip() for v in values]
                                        if q["kind"] == QuestionKind.CODE_COMPLETION else values)
                elif q.get("kind") in DIRECT_KINDS:
                    answer, = values
                    answers[q["id"]] = answer
                elif q.get("kind") == QuestionKind.CODING:
                    source, = values
                    answers[q["id"]] = source.replace("\r\n", "\n")
                else:
                    choice, = values
                    answers[q["id"]] = int(choice)
            before = reward_summary(request.user)
            result = submit_quiz(request.user, lesson_id, answers)
            request.session[f"result-{lesson_id}"] = {
                **result, **new_rewards(before, reward_summary(request.user))}
        except ValidationError as exc:
            return HttpResponseBadRequest(exc.messages[0], content_type="text/plain")
        except (KeyError, ValueError):
            return HttpResponseBadRequest("Please submit a valid choice for every question and blank.")
        return redirect("lesson", lesson_id=lesson_id)
    result = request.session.pop(f"result-{lesson_id}", None)
    latest = Attempt.objects.filter(learner=request.user, lesson_id=lesson_id).order_by("-pk").first()
    if latest:
        for q in lesson["questions"]:
            if q.get("kind") == QuestionKind.CODING:
                q["program"] = latest.answers.get(str(q["id"]))
    if result and latest and latest.pk == result["attempt_id"]:
        result["percent"] = round(100 * latest.correct / latest.total, 1)
        questions = {q["id"]: q for q in lesson["questions"]}
        for question in latest.lesson.questions.filter(kind__in=DIRECT_KINDS):
            selected = latest.answers[str(question.pk)]
            questions[question.pk]["previous"] = {"answer": selected, "correct": grade_direct(question, selected)}
        for blank in latest.lesson.questions.filter(kind__in=GAP_KINDS):
            selected = latest.answers[str(blank.pk)]
            marks = grade_blanks(blank, selected)
            questions[blank.pk]["feedback"] = list(zip(selected, marks))
    return render(request, "home.html", {
        "lesson": lesson, "result": result, "review": latest,
        "history": lesson_history(request.user, lesson_id),
        "rewards": reward_summary(request.user)})


def over_limit(key, maximum):
    if cache.add(key, 1, timeout=60):
        return False
    try:
        return cache.incr(key) > maximum
    except ValueError:  # The minute expired between add and incr.
        return False


@login_required
@require_http_methods(["POST"])
def run_python(request):
    key = f"python-run-{request.user.pk}"
    if over_limit(key, 30):
        return JsonResponse({"ok": False, "output": "Wait a minute before running again."}, status=429)
    try:
        source = request.POST.get("source")
        stdin = request.POST.get("stdin", "")
        ok, output = execute(source, stdin)
    except ValidationError as exc:
        return JsonResponse({"ok": False, "output": exc.messages[0]}, status=400)
    result = {"ok": ok, "output": output}
    question = request.POST.get("question", "")
    if question.isascii() and question.isdigit() and len(question) <= 19:
        result["debug"] = receipt(request.user.pk, int(question), source, stdin, ok, output)
    return JsonResponse(result)
