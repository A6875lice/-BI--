"""URL-маршруты BI-модуля: отчётные формы Р-М1–Р-М5, Р-С1–Р-С3, Р-Л1–Р-Л3 и журналы."""
from django.urls import path

from core.pages import page
from core.registry import pages_of_app

urlpatterns = [
    path(p["path"], page, {"key": p["key"]}, name=p["name"])
    for p in pages_of_app("bi")
]
