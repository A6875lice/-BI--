"""URL-маршруты общих страниц (публичная часть) и экранов app=core из реестра."""
from django.urls import path

from . import views
from .pages import page
from .registry import pages_of_app

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("news/", views.news_list, name="news_list"),
    path("news/<int:pk>/", views.news_detail, name="news_detail"),
    path("faq/", views.faq, name="faq"),
    path("contacts/", views.contacts, name="contacts"),
    path("feedback/", views.feedback, name="feedback"),
    path("request/", views.corporate_request, name="request"),
]

urlpatterns += [
    path(p["path"], page, {"key": p["key"]}, name=p["name"])
    for p in pages_of_app("core")
]
