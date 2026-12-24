from django.urls import path
from . import views

app_name = "studio"
urlpatterns = [
    path("", views.index, name="index"),
    path("new/", views.course_form, name="create"),
    path("<int:pk>/", views.course_detail, name="course"),
    path("<int:pk>/edit/", views.course_form, name="rename"),
]
