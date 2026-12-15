"""URL-маршруты подсистемы потоков, контингента, прогресса и ввода результатов."""
from django.urls import path

from core.pages import page
from core.registry import pages_of_app

urlpatterns = [
    path(p["path"], page, {"key": p["key"]}, name=p["name"])
    for p in pages_of_app("training")
]
