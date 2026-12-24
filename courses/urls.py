from django.urls import path
from . import views

app_name = "studio"
urlpatterns = [
    path("", views.index, name="index"),
    path("new/", views.course_form, name="create"),
    path("<int:pk>/", views.course_detail, name="course"),
    path("<int:pk>/edit/", views.course_form, name="rename"),
    path("<int:course_id>/lessons/new/", views.lesson_form, name="new_lesson"),
    path("lessons/<int:pk>/edit/", views.lesson_form, name="edit_lesson"),
]
