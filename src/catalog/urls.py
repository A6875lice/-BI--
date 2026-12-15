"""URL-маршруты каталога программ и раздела для корпоративных заказчиков."""
from django.urls import path

from . import views
from core.pages import page
from core.registry import pages_of_app

urlpatterns = [
    path("programs/", views.program_list, name="program_list"),
    path("programs/<int:pk>/", views.program_detail, name="program_detail"),
    path("corporate/", views.corporate, name="corporate"),
]

# экраны реестра, отнесённые к подсистеме каталога (пока нет)
urlpatterns += [
    path(p["path"], page, {"key": p["key"]}, name=p["name"])
    for p in pages_of_app("catalog")
]
