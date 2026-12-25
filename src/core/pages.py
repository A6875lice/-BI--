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
from .records import build_form, can_create
from .templatetags.ais import display_cell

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
    sl = parse_slice(request)
    provider = PROVIDERS.get(spec["key"])
    data = None
    if provider:
        data = (provider(request, sl, pk=pk) if spec["key"] in PK_PAGES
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
    params.pop("create", None)
    base = ("%s&" % params.urlencode() if params else "")
    creating = bool(request.GET.get("create"))

    create_form = None
    key = spec["key"]
    if can_create(key):
        if request.method == "POST" and request.POST.get("action") == "create":
            create_form = build_form(key, request, data=request.POST)
            if create_form.is_valid():
                obj = create_form.save()
                messages.success(request, "Запись добавлена: %s" % obj)
                return redirect(request.path)
        elif creating:
            create_form = build_form(key, request)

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
        "note_label": "Примечание" if data else "Контур экрана",
        "extra": spec["extra"],
        "object_pk": pk,
        "detail_fields": (data.get("fields") if data else None) or [],
        "can_create": can_create(key),
        "create_form": create_form,
        "show_create": create_form is not None,
        "create_href": "%s?%screate=1" % (request.path, base),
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
