"""Общие представления: главная страница публичной части."""
from django.shortcuts import render


def home(request):
    """Главная страница публичного веб-ресурса (каркас)."""
    return render(request, "home.html")
