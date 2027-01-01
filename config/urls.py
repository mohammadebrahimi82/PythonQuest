from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path
from accounts.views import register
from learning.views import home, run_python
from tutor.views import chat_api

urlpatterns = [
    path("python/run/", run_python, name="run_python"),
    path("tutor/chat/", chat_api, name="tutor_chat"),
    path("studio/", include("courses.urls")),
    path("accounts/login/", LoginView.as_view(), name="login"),
    path("accounts/register/", register, name="register"),
    path("accounts/logout/", LogoutView.as_view(next_page="login"), name="logout"),
    path("", home, name="home"),
    path("lessons/<int:lesson_id>/", home, name="lesson"),
]
