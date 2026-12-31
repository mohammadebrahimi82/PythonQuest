from django.contrib.auth.decorators import login_required, permission_required
from django.views.decorators.http import require_POST
from django.core.exceptions import PermissionDenied
from ai_core.questions import DraftError, draft_question
from django.core.exceptions import ValidationError
from .services import publish_lesson
from django.contrib import messages
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render

from .authoring import owned_course, owned_lesson, teacher_page
from .ai_exercises import EDITORS, checked_form
from django.urls import reverse
from .forms import CourseForm, LessonForm, QuestionForm
from .models import Course, Lesson, Question
from .question_types import QuestionKind


@teacher_page
def index(request):
    courses = Course.objects.filter(teacher=request.user).annotate(
        size=Count("lessons")).order_by("-pk")
    return render(request, "courses/index.html", {"courses": courses})


@teacher_page
def course_form(request, pk=None):
    course = owned_course(request, pk) if pk else Course(teacher=request.user)
    form = CourseForm(request.POST if request.method == "POST" else None, instance=course)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Course saved.")
        return redirect("studio:course", course.pk)
    return render(request, "courses/form.html", {
        "form": form, "heading": "Rename course" if pk else "New course", "course": course})


@teacher_page
def course_detail(request, pk):
    course = owned_course(request, pk)
    return render(request, "courses/course.html", {"course": course})


@teacher_page
def lesson_form(request, course_id=None, pk=None):
    if pk:
        lesson = owned_lesson(request, pk)
        course = lesson.course
    else:
        course = owned_course(request, course_id)
        last = course.lessons.order_by("-position").first()
        lesson = Lesson(course=course, position=last.position + 1 if last else 1)
    form = LessonForm(request.POST if request.method == "POST" else None, instance=lesson)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Draft saved. Learners will see it after you approve and publish it.")
        return redirect("studio:course", course.pk)
    return render(request, "courses/form.html", {
        "form": form, "course": course, "kind": "lesson",
        "heading": "Edit lesson" if pk else "New lesson"})


@teacher_page
def quiz(request, pk):
    lesson = owned_lesson(request, pk)
    return render(request, "courses/quiz.html", {"lesson": lesson, "course": lesson.course})


@teacher_page
def question_form(request, pk, question_id=None):
    lesson = owned_lesson(request, pk)
    question = (get_object_or_404(lesson.questions, pk=question_id, kind=QuestionKind.MCQ) if question_id
                else Question(lesson=lesson))
    form = QuestionForm(request.POST if request.method == "POST" else None, question=question)
    if request.method == "POST" and form.is_valid():
        form.save_draft(question)
        messages.success(request, "Question saved.")
        return redirect("studio:quiz", pk)
    return render(request, "courses/form.html", {
        "form": form, "course": lesson.course, "lesson": lesson, "kind": "question",
        "heading": "Edit question" if question_id else "New question"})


@teacher_page
def remove_question(request, pk, question_id):
    lesson = owned_lesson(request, pk)
    question = get_object_or_404(lesson.questions, pk=question_id)
    if request.method == "POST":
        question.delete()
        messages.success(request, "Question removed.")
        return redirect("studio:quiz", pk)
    return render(request, "courses/remove.html", {
        "question": question, "course": lesson.course, "lesson": lesson})


@teacher_page
def preview(request, pk):
    lesson = owned_lesson(request, pk, editable=request.method == "POST")
    if request.method == "POST":
        try:
            publish_lesson(request.user, pk)
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            # Publish only this lesson. Sibling drafts remain private.
            Course.objects.filter(pk=lesson.course_id).update(published=True)
            messages.success(request, "Published. Learners can now open this lesson.")
            return redirect("studio:course", lesson.course_id)
    return render(request, "courses/preview.html", {
        "course": lesson.course, "lesson": lesson,
        "questions": lesson.questions.order_by("pk").prefetch_related("choices")})


@login_required
@permission_required("courses.change_lesson", raise_exception=True)
@require_POST
def suggest(request, pk):
    # A generation request never writes or holds a database lock while waiting.
    lesson = get_object_or_404(Lesson, pk=pk, course__teacher=request.user)
    if lesson.published:
        raise PermissionDenied
    focus = request.POST.get("focus", "").strip()[:400]
    try:
        kind = request.POST.get("kind", "MCQ")
        if kind not in QuestionKind.values:
            raise ValueError("Choose a question format.")
        initial = draft_question(lesson, focus, kind)
        if kind in EDITORS:
            form = checked_form(initial, lesson, review=True)
            _, route, template = EDITORS[kind]
            return render(request, f"courses/{template}.html", {
                "form": form, "kind": kind, "course": lesson.course, "lesson": lesson,
                "save_url": reverse("studio:" + route, args=[lesson.pk])})
    except (DraftError, ValueError) as exc:
        messages.error(request, str(exc))
        return render(request, "courses/quiz.html", {
            "course": lesson.course, "lesson": lesson, "focus": focus, "selected": kind})
    form = QuestionForm(question=Question(lesson=lesson))
    form.initial.update(initial)
    if not initial["prompt"] or not initial["explanation"]:
        form = QuestionForm(initial, question=Question(lesson=lesson))
    return render(request, "courses/form.html", {
        "form": form, "course": lesson.course, "lesson": lesson, "kind": "question",
        "heading": "Review AI question", "suggested": True})


@teacher_page
def exercise_form(request, pk, question_id=None, kind=QuestionKind.FILL_BLANK):
    lesson = owned_lesson(request, pk)
    question = (get_object_or_404(lesson.questions, pk=question_id, kind=kind)
                if question_id else Question(lesson=lesson, kind=kind))
    form_class, _, template = EDITORS[kind]
    form = form_class(request.POST if request.method == "POST" else None, question=question)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Question saved.")
        return redirect("studio:quiz", pk)
    return render(request, f"courses/{template}.html", {"kind": kind,
        "form": form, "lesson": lesson, "course": lesson.course})
