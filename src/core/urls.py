"""URL-маршруты общих страниц (публичная часть)."""
from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
]
