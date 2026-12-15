# -*- coding: utf-8 -*-
"""Представления реестровых страниц системы (кабинеты ролей).

Состав экранов, их заголовки, фильтры и колонки описаны в core/registry.py —
отсюда же строятся маршруты (urls.py приложений) и боковые меню кабинетов,
чтобы описание экрана и его реализация не расходились.
"""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import render

from .registry import BY_KEY, ROLE_TITLES, menu_of_role, user_role


def role_view(view):
    """Проверка роли выполняемого экрана: чужая страница — отказ 403."""

    @wraps(view)
    @login_required
    def wrapper(request, key, *args, **kwargs):
        spec = BY_KEY.get(key)
        if spec is None:
            raise Http404("Страница не описана в реестре: %s" % key)
        if user_role(request.user) not in (spec["role"], "admin"):
            return render(request, "403.html", {
                "page_title": "Доступ запрещён",
                "reason": "Экран «%s» относится к роли «%s»." % (
                    spec["title"], ROLE_TITLES[spec["role"]]),
            }, status=403)
        return view(request, spec, *args, **kwargs)

    return wrapper


@role_view
def page(request, spec, pk=None):
    """Каркасный экран кабинета: заголовок, фильтры, показатели, таблица данных."""
    context = {
        "spec": spec,
        "page_title": spec["title"],
        "page_subtitle": spec["subtitle"],
        "columns": spec["columns"],
        "filters": spec["filters"],
        "kpi": spec["kpi"],
        "rows": [],                      # наполняется после реализации моделей
        "data_source": spec["source"],
        "formats": spec["formats"],
        "draft_note": spec["note"],
        "extra": spec["extra"],
        "object_pk": pk,
        "menu": menu_of_role(spec["role"]),
        "section_name": ROLE_TITLES[spec["role"]],
        "role": spec["role"],
        "breadcrumbs": [
            ("Главная", "/"),
            (ROLE_TITLES[spec["role"]], "/" + menu_of_role(spec["role"])[0][0].lstrip("/")),
            (spec["title"], ""),
        ],
    }
    if spec["kind"] in ("dashboard", "report"):
        context["chart"] = {
            "title": "Распределение слушателей по этапам обучения",
            "id": "chart_%s" % spec["key"],
            "type": "bar",
            "labels": '["зачислен", "доступ", "обучение", "модули", "аттестация", "документ"]',
            "values": "[0, 0, 0, 0, 0, 0]",
            "color": "#0d6efd",
        }
    return render(request, "core/page.html", context)
