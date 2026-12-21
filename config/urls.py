from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from learning.views import home

urlpatterns = [
    path("accounts/login/", LoginView.as_view(), name="login"),
    path("accounts/logout/", LogoutView.as_view(next_page="login"), name="logout"),
    path("", home, name="home"),
    path("lessons/<int:lesson_id>/", home, name="lesson"),
]
