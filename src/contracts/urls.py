"""URL-маршруты подсистемы заказчиков и договоров (реестровые экраны из core/registry.py)."""
from django.urls import path

from core.pages import page
from core.registry import pages_of_app

urlpatterns = [
    path(p["path"], page, {"key": p["key"]}, name=p["name"])
    for p in pages_of_app("contracts")
]
