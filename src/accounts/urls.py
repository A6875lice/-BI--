"""URL-маршруты входа, регистрации и управления пользователями."""
from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views
from core.pages import page
from core.registry import pages_of_app

urlpatterns = [
    path("accounts/login/", views.login_view, name="login"),
    path("accounts/logout/", LogoutView.as_view(next_page="home"), name="logout"),
    path("accounts/register/", views.register_view, name="register"),
]

urlpatterns += [
    path(p["path"], page, {"key": p["key"]}, name=p["name"])
    for p in pages_of_app("accounts")
]
