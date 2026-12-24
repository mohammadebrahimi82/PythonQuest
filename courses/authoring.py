"""All writes use the course owner and the existing teacher permission."""
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_http_methods

from .models import Course, Lesson


def teacher_page(view):
    allowed = permission_required("courses.change_lesson", raise_exception=True)
    return login_required(allowed(require_http_methods(["GET", "POST"])(transaction.atomic(view))))


def owned_course(request, pk):
    courses = Course.objects.filter(teacher=request.user)
    if request.method == "POST":
        courses = courses.select_for_update()
    return get_object_or_404(courses, pk=pk)


def owned_lesson(request, pk, *, editable=True):
    lessons = Lesson.objects.filter(course__teacher=request.user).select_related("course")
    if request.method == "POST":
        lessons = lessons.select_for_update()
    lesson = get_object_or_404(lessons, pk=pk)
    if editable and lesson.published:
        raise PermissionDenied("Published lessons are locked.")
    return lesson
