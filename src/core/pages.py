# -*- coding: utf-8 -*-
"""Представления реестровых страниц системы (кабинеты ролей).

Состав экранов, их заголовки, фильтры и колонки описаны в core/registry.py —
отсюда же строятся маршруты (urls.py приложений) и боковые меню кабинетов,
чтобы описание экрана и его реализация не расходились.

Наполнение отчётных форм считается в bi/reports.py: одна и та же выборка уходит
в таблицу на экране и в файл .xlsx, который выдаёт параметр `?export=xlsx`
(кнопка «Экспорт»). Каждый выпуск записывается в журнал report_log.
"""
import json
from datetime import date
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render

from bi.docx import docx_response
from bi.models import ReportForm, ReportLog
from bi.reports import PK_PAGES, PROVIDERS, form_code_of, parse_slice, slice_text
from bi.xlsx import xlsx_response
from catalog.models import Program
from contracts.models import Contract, CorporateClient
from training.models import Cohort, IssuedDocument, Teacher

from .registry import BY_KEY, ROLE_TITLES, menu_of_role, user_role
from .templatetags.ais import display_cell

# Варианты выпадающих фильтров берём из справочников, чтобы в списке были только
# те значения, которые действительно есть в базе (иначе фильтр «не найдёт» срез).
FILTER_CHOICES = {
    "client": lambda: list(CorporateClient.objects.values_list("name", flat=True)),
    "program": lambda: list(Program.objects.filter(cohorts__isnull=False)
                           .distinct().values_list("code", flat=True)),
    "cohort": lambda: list(Cohort.objects.values_list("name", flat=True)),
    "contract": lambda: list(Contract.objects.values_list("contract_number", flat=True)),
    "teacher": lambda: list(Teacher.objects.values_list("full_name", flat=True)),
    "doc_type": lambda: list(IssuedDocument.objects.values_list("doc_type", flat=True).distinct()),
}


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


def _filters(spec, sl):
    """Список фильтров экрана: варианты из базы и уже выбранные значения."""
    out = []
    for item in spec["filters"]:
        f = dict(item)
        values = f.get("options")
        if f["name"] in FILTER_CHOICES:
            live = FILTER_CHOICES[f["name"]]()
            if live:
                values = live
        f["options"] = values or []
        f["value"] = sl.get(f["name"]) or ""
        out.append(f)
    return out


@role_view
def page(request, spec, pk=None):
    """Каркасный экран кабинета: заголовок, фильтры, показатели, таблица данных."""
    sl = parse_slice(request)
    provider = PROVIDERS.get(spec["key"])
    data = None
    if provider:
        data = (provider(request, sl, cohort_pk=pk) if spec["key"] in PK_PAGES
                else provider(request, sl))
    export_formats = [f for f in ("xlsx", "docx") if data and f in spec["formats"]]
    can_export = bool(export_formats)
    slice_note = slice_text(sl)

    wanted = request.GET.get("export")
    if wanted:
        if wanted not in export_formats:
            messages.warning(request, "Выгрузка в .%s для экрана «%s» не настроена."
                             % (wanted, spec["title"]))
            return redirect(request.path)
        return _export(request, spec, data, slice_note, wanted)

    columns = data["columns"] if data else spec["columns"]
    rows = data["rows"] if data else []
    kpi_src = (data.get("kpi") if data else None) or spec["kpi"]
    kpi = [dict(item, value=display_cell(item.get("value"))) for item in kpi_src]

    chart = None
    # провайдер может явно запретить диаграмму («chart»: None) — тогда служебный
    # нулевой график не показывается: на форме с данными он выглядел бы показателем
    raw_chart = data.get("chart") if data else None
    chart_declared = bool(data) and "chart" in data
    if raw_chart:
        chart = {
            "title": raw_chart["title"], "id": raw_chart["chart_id"], "type": raw_chart["type"],
            "labels": json.dumps(raw_chart["labels"], ensure_ascii=False),
            "values": json.dumps(raw_chart["values"]), "color": raw_chart["color"],
        }
    elif not chart_declared and spec["kind"] in ("dashboard", "report"):
        chart = {
            "title": "Распределение слушателей по этапам обучения",
            "id": "chart_%s" % spec["key"], "type": "bar",
            "labels": json.dumps(["зачислен", "доступ", "обучение", "модули",
                                  "аттестация", "документ"], ensure_ascii=False),
            "values": "[0, 0, 0, 0, 0, 0]", "color": "#0d6efd",
        }

    params = request.GET.copy()
    params.pop("export", None)
    base = ("%s&" % params.urlencode() if params else "")

    context = {
        "spec": spec,
        "page_title": spec["title"],
        "page_subtitle": spec["subtitle"],
        "columns": columns,
        "filters": _filters(spec, sl),
        "kpi": kpi,
        "rows": rows,
        "data_source": spec["source"],
        "formats": export_formats,
        "can_export": can_export,
        "export_urls": {f: "%s?%sexport=%s" % (request.path, base, f) for f in export_formats},
        "draft_note": data.get("note") if data and data.get("note") else spec["note"],
        # на наполненной форме примечание — расчётный факт, а не пометка о каркасе
        "note_label": "Примечание" if data else "Контур экрана",
        "extra": spec["extra"],
        "object_pk": pk,
        "chart": chart,
        "menu": menu_of_role(spec["role"]),
        "section_name": ROLE_TITLES[spec["role"]],
        "role": spec["role"],
        "breadcrumbs": [
            ("Главная", "/"),
            (ROLE_TITLES[spec["role"]], "/" + menu_of_role(spec["role"])[0][0].lstrip("/")),
            (spec["title"], ""),
        ],
    }
    return render(request, "core/page.html", context)


def _export(request, spec, data, slice_note, fmt="xlsx"):
    """Выдача файла формы (.xlsx или .docx) по выборке экрана и запись в report_log."""
    code = spec.get("code") or form_code_of(spec["title"]) or spec["key"]
    ReportLog.objects.create(
        user=request.user,
        form=ReportForm.objects.filter(form_code=code).first(),
        report_type=code,
        file_format=fmt,
        params=slice_note[:500],
    )
    common = dict(
        title=spec["title"],
        subtitle=spec["subtitle"],
        columns=list(data["columns"]),
        rows=data["rows"],
        slice_text=slice_note,
        source=spec["source"],
        author="пользователь %s (%s)" % (request.user.get_username(),
                                        ROLE_TITLES.get(user_role(request.user), "—")),
    )
    filename = "%s_%s.%s" % (code, date.today().isoformat(), fmt)
    if fmt == "docx":
        return docx_response(filename=filename, **common)
    return xlsx_response(filename=filename, sheet=code, **common)
