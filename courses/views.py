from django.contrib import messages
from django.db.models import Count
from django.shortcuts import redirect, render

from .authoring import owned_course, owned_lesson, teacher_page
from .forms import CourseForm, LessonForm
from .models import Course, Lesson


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
        messages.success(request, "Lesson saved as a draft.")
        return redirect("studio:course", course.pk)
    return render(request, "courses/form.html", {
        "form": form, "course": course, "kind": "lesson",
        "heading": "Edit lesson" if pk else "New lesson"})
