from django.urls import path
from .question_types import QuestionKind
from . import generation, views

app_name = "studio"
urlpatterns = [
    path("generate/", generation.generate, name="generate_course"),
    path("<int:pk>/generate/", generation.generate, name="generate_lesson"),
    path("", views.index, name="index"),
    path("new/", views.course_form, name="create"),
    path("<int:pk>/", views.course_detail, name="course"),
    path("<int:pk>/edit/", views.course_form, name="rename"),
    path("<int:course_id>/lessons/new/", views.lesson_form, name="new_lesson"),
    path("lessons/<int:pk>/edit/", views.lesson_form, name="edit_lesson"),
    path("lessons/<int:pk>/quiz/", views.quiz, name="quiz"),
    path("lessons/<int:pk>/boolean/new/", views.exercise_form, {"kind": QuestionKind.TRUE_FALSE}, name="new_boolean"),
    path("lessons/<int:pk>/boolean/<int:question_id>/", views.exercise_form, {"kind": QuestionKind.TRUE_FALSE}, name="edit_boolean"),
    path("lessons/<int:pk>/short/new/", views.exercise_form, {"kind": QuestionKind.SHORT_TEXT}, name="new_short"),
    path("lessons/<int:pk>/short/<int:question_id>/", views.exercise_form, {"kind": QuestionKind.SHORT_TEXT}, name="edit_short"),
    path("lessons/<int:pk>/program/new/", views.exercise_form, {"kind": QuestionKind.CODING}, name="new_program"),
    path("lessons/<int:pk>/program/<int:question_id>/", views.exercise_form, {"kind": QuestionKind.CODING}, name="edit_program"),
    path("lessons/<int:pk>/complete/new/", views.exercise_form, {"kind": QuestionKind.CODE_COMPLETION}, name="new_completion"),
    path("lessons/<int:pk>/complete/<int:question_id>/", views.exercise_form, {"kind": QuestionKind.CODE_COMPLETION}, name="edit_completion"),
    path("lessons/<int:pk>/blanks/new/", views.exercise_form, name="new_blank"),
    path("lessons/<int:pk>/blanks/<int:question_id>/", views.exercise_form, name="edit_blank"),
    path("lessons/<int:pk>/quiz/new/", views.question_form, name="new_question"),
    path("lessons/<int:pk>/quiz/<int:question_id>/", views.question_form, name="edit_question"),
    path("lessons/<int:pk>/quiz/<int:question_id>/remove/", views.remove_question, name="remove"),
    path("lessons/<int:pk>/preview/", views.preview, name="preview"),
    path("lessons/<int:pk>/quiz/suggest/", views.suggest, name="suggest"),
]
