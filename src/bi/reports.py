# -*- coding: utf-8 -*-
"""Провайдеры данных отчётных форм (BI-модуль, п. 1.4 и п. 2.5.4 ТЗ).

На каждый ключ страницы реестра здесь лежит функция, которая по параметрам среза
и роли пользователя возвращает колонки и строки формы. Один и тот же набор данных
показывается на экране и выгружается в .xlsx, поэтому значения в файле и на
странице не расходятся (тест ТК-32).

Правила расчёта повторяют контрольные запросы п. 2.5.4 отчёта: запрос № 3
(воронка этапов), № 4 и № 7 (завершаемость), № 5 (динамика наборов), № 6
(средний балл), № 8 (нагрузка преподавателей: часы агрегируются по
`teaching_assignments` до соединения с зачислениями, иначе суммы завышаются),
запрос № 8а (своевременность выдачи документов).

Признак отставания (столбец «Отставание» в Р-С1 и «Доля отстающих» в Р-М1):
зачисление активно (статус «зачислен» или «обучается») и при этом либо не закрыт
ни один модуль, хотя поток идёт 14 дней и больше, либо доля закрытых модулей
отстаёт от прошедшей доли срока потока более чем на 25 процентных пунктов.

Значения возвращаются типизированными (date, int, float, None): экран форматирует
их фильтром `display_cell`, а .xlsx получает настоящие даты и числа.
"""
import re
from datetime import date, datetime

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth

from accounts.models import client_of, listener_of, teacher_of
from bi.models import ReportLog
from core.registry import ADMIN, CLIENT, LISTENER, MANAGER, PAGES, ROLE_TITLES, TEACHER, user_role
from training.models import Cohort, Enrollment, IssuedDocument, LearningResult, ProgressEvent, TeachingAssignment

ACTIVE_STATUSES = ("зачислен", "обучается")
DONE_STATUS = "завершил"
EXCLUDED_STATUS = "исключён"
STAGE_ORDER = [stage for stage, _ in ProgressEvent.STAGES]
STAGE_LABELS = dict(ProgressEvent.STAGES)
MONTHS_RU = {
    1: "январь", 2: "февраль", 3: "март", 4: "апрель", 5: "май", 6: "июнь",
    7: "июль", 8: "август", 9: "сентябрь", 10: "октябрь", 11: "ноябрь", 12: "декабрь",
}

PROVIDERS = {}
# Страницы, провайдер которых принимает идентификатор объекта из маршрута.
PK_PAGES = {"teacher_gradesheet"}


def provider(key):
    """Регистрация провайдера данных страницы реестра."""
    def decorator(func):
        PROVIDERS[key] = func
        return func
    return decorator


def form_code_of(title):
    """Код формы из заголовка страницы: «Р-М1 · Сводный отчёт…» → «Р-М1»."""
    return title.split("·")[0].strip() if "·" in title else ""


def form_title_of(code):
    """Наименование формы по коду — из реестра страниц (справочник report_forms пуст)."""
    for spec in PAGES:
        if form_code_of(spec["title"]) == code:
            return spec["title"].split("·", 1)[1].strip()
    return "—"


# ---------------------------------------------------------------- срез и доступ

def _as_date(value):
    for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except (AttributeError, TypeError, ValueError):
            continue
    return None


def parse_slice(request):
    """Параметры среза из строки запроса — фильтры формы (таблица 1.4а ТЗ)."""
    get = request.GET

    def text(name):
        return (get.get(name) or "").strip()

    period = text("period")
    bounds = re.findall(r"\d{2}\.\d{2}\.\d{4}", period)
    as_of = _as_date(text("as_of")) or date.today()
    year = text("year")
    return {
        "client": text("client"),
        "program": text("program"),
        "cohort": text("cohort"),
        "contract": text("contract"),
        "doc_type": text("doc_type"),
        "teacher": text("teacher"),
        "year": year if year.isdigit() else None,
        "date_from": _as_date(bounds[0]) if bounds else None,
        "date_to": _as_date(bounds[1]) if len(bounds) > 1 else None,
        "as_of": as_of,
        "period": period,
    }


def slice_text(sl, scope_note=""):
    """Человекочитаемое описание среза: подписывает файл и попадает в журнал."""
    parts = []
    if scope_note:
        parts.append(scope_note)
    for key, label in (("contract", "договор"), ("client", "заказчик"), ("program", "программа"),
                       ("cohort", "поток"), ("teacher", "преподаватель"),
                       ("doc_type", "тип документа"), ("year", "год"), ("period", "период")):
        if sl.get(key):
            parts.append("%s: %s" % (label, sl[key]))
    if sl.get("date_from"):
        parts.append("дата с %s%s" % (
            sl["date_from"].strftime("%d.%m.%Y"),
            " по %s" % sl["date_to"].strftime("%d.%m.%Y") if sl.get("date_to") else ""))
    parts.append("дата отсечения: %s" % sl["as_of"].strftime("%d.%m.%Y"))
    return "; ".join(parts)


def scope_and_filter(request, sl, cohort_pk=None):
    """Выборка зачислений: сначала право роли, затем параметры среза."""
    qs = Enrollment.objects.select_related(
        "listener__client", "cohort__program", "cohort__contract__client",
        "cohort__teacher", "status",
    )
    user = request.user
    role = user_role(user)
    if role == CLIENT:
        client = client_of(user)
        qs = qs.filter(listener__client_id=client.id) if client else qs.none()
    elif role == TEACHER:
        teacher = teacher_of(user)
        qs = qs.filter(cohort__teacher_id=teacher.id) if teacher else qs.none()
    elif role == LISTENER:
        listener = listener_of(user)
        qs = qs.filter(listener_id=listener.id) if listener else qs.none()
    else:
        role = MANAGER

    if cohort_pk is not None:
        qs = qs.filter(cohort_id=cohort_pk)
    if sl["client"]:
        qs = qs.filter(Q(listener__client__name=sl["client"]) |
                       Q(cohort__contract__client__name=sl["client"]))
    if sl["program"]:
        qs = qs.filter(cohort__program__code=sl["program"])
    if sl["cohort"]:
        qs = qs.filter(cohort__name=sl["cohort"])
    if sl["contract"]:
        qs = qs.filter(cohort__contract__contract_number=sl["contract"])
    if sl["teacher"]:
        qs = qs.filter(cohort__teacher__full_name=sl["teacher"])
    if sl["year"]:
        qs = qs.filter(enroll_date__year=int(sl["year"]))
    if sl["date_from"]:
        qs = qs.filter(enroll_date__gte=sl["date_from"])
    if sl["date_to"]:
        qs = qs.filter(enroll_date__lte=sl["date_to"])
    qs = qs.filter(enroll_date__lte=sl["as_of"])
    return list(qs.order_by("cohort__name", "listener__full_name")), role


# --------------------------------------------------------- расчёт показателей

def enrich(enrollments, as_of):
    """Показатели по каждому зачислению: этап, модули, результаты, документы.

    Связанные таблицы читаются одним запросом на таблицу (N+1 только за модулями
    программы — справочник маленький).
    """
    ids = [e.pk for e in enrollments]
    events = ProgressEvent.objects.filter(enrollment_id__in=ids, event_date__lte=as_of) \
        .values("enrollment_id", "stage", "event_date")
    results = LearningResult.objects.filter(enrollment_id__in=ids,
                                           completion_date__lte=as_of) \
        .values("enrollment_id", "module_id", "attempt", "grade", "attendance",
                "status__name", "completion_date") \
        .order_by("enrollment_id", "module_id", "attempt")
    docs = IssuedDocument.objects.filter(enrollment_id__in=ids) \
        .values("enrollment_id", "doc_type", "doc_number", "issue_date", "send_date",
                "status__name")

    ev_by, res_by, doc_by = {}, {}, {}
    for row in events:
        ev_by.setdefault(row["enrollment_id"], []).append(row)
    for row in results:
        res_by.setdefault(row["enrollment_id"], []).append(row)
    for row in docs:
        doc_by.setdefault(row["enrollment_id"], []).append(row)

    out = []
    for e in enrollments:
        evs = ev_by.get(e.pk, [])
        reached = [STAGE_ORDER.index(row["stage"]) for row in evs if row["stage"] in STAGE_ORDER]
        stages = {row["stage"] for row in evs}
        rows = res_by.get(e.pk, [])
        last_attempt = {}
        for row in rows:                       # пересдача важнее первой попытки
            last_attempt[row["module_id"]] = row
        passed = sum(1 for row in last_attempt.values() if row["status__name"] == "зачтено")
        grades = [row["grade"] for row in rows if row["grade"] is not None]
        closed = [row["completion_date"] for row in rows if row["completion_date"]]
        attested = [row["completion_date"] for row in rows
                    if row["status__name"] == "зачтено" and row["completion_date"]]
        total = e.cohort.program.modules.count()
        out.append({
            "enrollment": e,
            "stages": stages,
            "stage_index": max(reached) if reached else -1,
            "stage_label": STAGE_LABELS[STAGE_ORDER[max(reached)]] if reached else "нет событий",
            "last_event": max((row["event_date"] for row in evs), default=None),
            "modules_total": total,
            "modules_passed": passed,
            "progress": round(passed / total * 100, 1) if total else 0.0,
            "grades": grades,
            "avg_grade": round(sum(grades) / len(grades), 2) if grades else None,
            "attempts": len(rows),
            "attest_date": max(attested) if attested else None,
            "close_date": max(closed) if closed else None,
            "module_results": last_attempt,
            "results": rows,
            "documents": doc_by.get(e.pk, []),
            "lagging": _is_lagging(e, passed, total, as_of),
        })
    return out


def _is_lagging(enrollment, passed, total, as_of):
    if enrollment.status.name not in ACTIVE_STATUSES or not total:
        return False
    cohort = enrollment.cohort
    span = max((cohort.end_date - cohort.start_date).days, 1)
    elapsed = max((as_of - cohort.start_date).days, 0)
    if passed == 0 and elapsed >= 14:
        return True
    return (passed / total) < (elapsed / span) - 0.25


def _pct(part, whole):
    return round(part / whole * 100, 1) if whole else 0.0


def _fmt(d):
    return d.strftime("%d.%m.%Y") if d else None


def _stage_counts(facts):
    return [sum(1 for row in facts if stage in row["stages"]) for stage in STAGE_ORDER]


def _chart(title, key, counts):
    return {"title": title, "chart_id": "chart_%s" % key, "type": "bar",
            "color": "#0d6efd", "labels": [STAGE_LABELS[s] for s in STAGE_ORDER],
            "values": counts}


# ============================================================ Р-М1 … Р-М5

@provider("report_m1")
def report_m1(request, sl):
    """Р-М1 · Сводный отчёт по договорам: контингент и этапы обучения."""
    enrollments, _ = scope_and_filter(request, sl)
    facts = enrich(enrollments, sl["as_of"])

    by_contract = {}
    for row in facts:
        by_contract.setdefault(row["enrollment"].cohort.contract, []).append(row)

    columns = ("Договор", "Заказчик", "Программа", "Срок", "План", "Зачислено",
               "Зачислен", "Доступ", "Обучение", "Модули", "Аттестация",
               "Документ выдан", "% завершаемости", "Доля отстающих")
    rows = []
    for contract, group in sorted(by_contract.items(), key=lambda kv: kv[0].contract_number):
        enrolled = len(group)
        completed = sum(1 for row in group if row["enrollment"].status.name == DONE_STATUS)
        lagging = sum(1 for row in group if row["lagging"])
        rows.append([
            contract.contract_number,
            contract.client.name,
            "; ".join(sorted({row["enrollment"].cohort.program.title for row in group})),
            "%s – %s" % (_fmt(contract.start_date), _fmt(contract.end_date)),
            contract.planned_listeners,
            enrolled,
            *_stage_counts(group),
            _pct(completed, enrolled),
            _pct(lagging, enrolled),
        ])

    return {
        "columns": columns,
        "rows": rows,
        "kpi": [
            {"label": "Зачислено", "value": len(facts), "note": "enrollments"},
            {"label": "Обучение идёт",
             "value": sum(1 for row in facts if row["enrollment"].status.name == "обучается")},
            {"label": "Завершили аттестацию", "value": sum(1 for row in facts if "attested" in row["stages"])},
            {"label": "Документов выдано",
             "value": sum(1 for row in facts if any(d["send_date"] for d in row["documents"]))},
        ],
        "chart": _chart("Распределение слушателей по этапам обучения", "report_m1", _stage_counts(facts)),
    }


@provider("report_m2")
def report_m2(request, sl):
    """Р-М2 · Реестр выдаваемых документов и задержка выдачи (запрос № 8а)."""
    enrollments, _ = scope_and_filter(request, sl)
    facts = enrich(enrollments, sl["as_of"])

    columns = ("Слушатель", "Заказчик", "Программа", "Тип документа", "Номер",
               "Дата оформления", "Дата выдачи", "Дней от аттестации", "Статус")
    rows = []
    for row in sorted(facts, key=lambda r: (r["enrollment"].listener.full_name,
                                            r["enrollment"].cohort.name)):
        e = row["enrollment"]
        for doc in sorted(row["documents"], key=lambda d: d["issue_date"]):
            if sl["doc_type"] and doc["doc_type"] != sl["doc_type"]:
                continue
            last = doc["send_date"] or sl["as_of"]
            rows.append([
                e.listener.full_name, e.listener.client.name, e.cohort.program.title,
                doc["doc_type"], doc["doc_number"], doc["issue_date"], doc["send_date"],
                (last - row["attest_date"]).days if row["attest_date"] else None,
                "выдан" if doc["send_date"] else "оформлен, не выдан",
            ])
        if "attested" in row["stages"] and not row["documents"]:
            rows.append([
                e.listener.full_name, e.listener.client.name, e.cohort.program.title,
                "не оформлен", None, None, None,
                (sl["as_of"] - row["attest_date"]).days if row["attest_date"] else None,
                "аттестация пройдена, документ не выдан",
            ])
    return {"columns": columns, "rows": rows, "chart": None}


@provider("report_m3")
def report_m3(request, sl):
    """Р-М3 · Нагрузка преподавателей за период (запрос № 8)."""
    period = sl["period"] if re.fullmatch(r"\d{4}-\d{2}", sl["period"] or "") \
        else datetime.now().strftime("%Y-%m")
    assignments = TeachingAssignment.objects.filter(Q(period=period) | Q(period__isnull=True))
    if sl["teacher"]:
        assignments = assignments.filter(teacher__full_name=sl["teacher"])

    # слушатели — отдельным подсчётом, чтобы присоединение зачислений
    # не размножало строки назначений (дефект BR-05)
    listeners = (Enrollment.objects.filter(cohort__teacher_id__isnull=False)
                 .values("cohort__teacher_id").annotate(cnt=Count("id")))
    listeners_by_teacher = {row["cohort__teacher_id"]: row["cnt"] for row in listeners}

    columns = ("Преподаватель", "Потоков", "Слушателей", "Часы план", "Часы факт",
               "Часов на слушателя", "Отклонение от плана")
    agg = (assignments.values("teacher_id", "teacher__full_name")
           .annotate(cohorts=Count("cohort_id", distinct=True),
                     planned=Sum("planned_hours"), fact=Sum("fact_hours"))
           .order_by("-planned"))
    rows = []
    for row in agg:
        planned, fact = row["planned"] or 0, row["fact"] or 0
        cnt = listeners_by_teacher.get(row["teacher_id"], 0)
        rows.append([
            row["teacher__full_name"], row["cohorts"], cnt, planned, fact,
            round(fact / cnt, 1) if cnt else None, fact - planned,
        ])
    return {"columns": columns, "rows": rows, "note": "период: %s" % period, "chart": None}


@provider("report_m4")
def report_m4(request, sl):
    """Р-М4 · Ведомость результатов: матрица «слушатель × модуль» (запросы № 2, 6)."""
    enrollments, _ = scope_and_filter(request, sl)
    facts = enrich(enrollments, sl["as_of"])
    widest = max(facts, key=lambda row: row["modules_total"], default=None)
    modules = list(widest["enrollment"].cohort.program.modules.order_by("seq_num")) if widest else []

    columns = tuple(["Слушатель", "Программа", "Поток"] +
                    ["Модуль %d" % m.seq_num for m in modules] +
                    ["Итоговая аттестация", "Попыток", "Средний балл", "Дата закрытия"])
    rows = []
    for row in facts:
        e = row["enrollment"]
        seq_of = {m.pk: m.seq_num for m in e.cohort.program.modules.all()}
        cells = {}
        for module_id, result in row["module_results"].items():
            seq = seq_of.get(module_id)
            if seq:
                mark = result["grade"] if result["grade"] is not None else "н/з"
                cells[seq] = "%s (%d поп.)" % (mark, result["attempt"]) if result["attempt"] > 1 else str(mark)
        rows.append(
            [e.listener.full_name, e.cohort.program.title, e.cohort.name] +
            [cells.get(m.seq_num) for m in modules] +
            [
                "зачтено" if "attested" in row["stages"] else "не зачтена",
                row["attempts"],
                row["avg_grade"],
                row["close_date"],
            ])
    return {"columns": columns, "rows": rows, "chart": None}


@provider("report_m5")
def report_m5(request, sl):
    """Р-М5 · Динамика наборов и завершаемости по месяцам (запросы № 5, 9)."""
    enrollments, _ = scope_and_filter(request, sl)
    facts = enrich(enrollments, sl["as_of"])

    by_month = {}
    for row in facts:
        by_month.setdefault(row["enrollment"].enroll_date.strftime("%Y-%m"), []).append(row)

    hours = {}
    for row in (TeachingAssignment.objects
                .annotate(month=TruncMonth("cohort__start_date"))
                .values("month").annotate(fact=Sum("fact_hours"))):
        if row["month"]:
            hours[row["month"].strftime("%Y-%m")] = row["fact"] or 0

    columns = ("Месяц", "Зачислено", "Программ", "Заказчиков", "Завершаемость, %",
               "Средний балл", "Часы преподавателей")
    rows = []
    for month in sorted(by_month):
        group = by_month[month]
        grades = [g for row in group for g in row["grades"]]
        completed = sum(1 for row in group if row["enrollment"].status.name == DONE_STATUS)
        rows.append([
            "%s %s" % (MONTHS_RU[int(month[5:])], month[:4]),
            len(group),
            len({row["enrollment"].cohort.program_id for row in group}),
            len({row["enrollment"].listener.client_id for row in group}),
            _pct(completed, len(group)),
            round(sum(grades) / len(grades), 2) if grades else None,
            hours.get(month, 0),
        ])
    return {"columns": columns, "rows": rows, "chart": None,
            "note": "часы преподавателей — по потокам, начатым в этом месяце"}


# ==================================================== Р-С1 … Р-С3 (заказчик)

@provider("report_c1")
def report_c1(request, sl):
    """Р-С1 · Ход обучения сотрудников организации (самообслуживание заказчика)."""
    enrollments, _ = scope_and_filter(request, sl)
    facts = enrich(enrollments, sl["as_of"])

    columns = ("Сотрудник", "Должность", "Программа", "Поток", "Текущий этап",
               "Модулей пройдено", "% прогресса", "Статус программы",
               "Последнее событие", "Отставание")
    rows = []
    for row in facts:
        e = row["enrollment"]
        status = e.status.name
        if status == DONE_STATUS:
            prog_status = "завершена"
        elif status == EXCLUDED_STATUS:
            prog_status = "не завершена: %s" % (e.replace_reason or "исключён, причина не указана")
        else:
            prog_status = "не завершена"
        rows.append([
            e.listener.full_name, e.listener.position, e.cohort.program.title, e.cohort.name,
            row["stage_label"], "%d из %d" % (row["modules_passed"], row["modules_total"]),
            row["progress"], prog_status, row["last_event"],
            "да" if row["lagging"] else "нет",
        ])

    return {
        "columns": columns,
        "rows": rows,
        "kpi": [
            {"label": "Всего сотрудников", "value": len({row["enrollment"].listener_id for row in facts})},
            {"label": "Активно обучаются",
             "value": sum(1 for row in facts if row["enrollment"].status.name in ACTIVE_STATUSES)},
            {"label": "Завершили программы",
             "value": sum(1 for row in facts if row["enrollment"].status.name == DONE_STATUS)},
            {"label": "Отстающих", "value": sum(1 for row in facts if row["lagging"])},
        ],
        "chart": _chart("Этапы обучения сотрудников организации", "report_c1", _stage_counts(facts)),
    }


@provider("report_c2")
def report_c2(request, sl):
    """Р-С2 · Выданные документы о квалификации сотрудников организации."""
    enrollments, _ = scope_and_filter(request, sl)
    docs = (IssuedDocument.objects.filter(enrollment__in=enrollments)
            .select_related("enrollment__listener", "enrollment__cohort__program")
            .order_by("-issue_date"))
    if sl["doc_type"]:
        docs = docs.filter(doc_type=sl["doc_type"])
    if sl["as_of"]:
        docs = docs.filter(issue_date__lte=sl["as_of"])

    columns = ("Сотрудник", "Программа", "Тип документа", "Номер", "Дата выдачи")
    return {"columns": columns, "rows": [[
        doc.enrollment.listener.full_name, doc.enrollment.cohort.program.title,
        doc.doc_type, doc.doc_number, doc.send_date,
    ] for doc in docs], "chart": None}


@provider("report_c3")
def report_c3(request, sl):
    """Р-С3 · Сводный отчёт по договору к закрытию периода (запросы № 4, 7)."""
    enrollments, _ = scope_and_filter(request, sl)
    facts = enrich(enrollments, sl["as_of"])

    by_contract = {}
    for row in facts:
        by_contract.setdefault(row["enrollment"].cohort.contract, []).append(row)

    columns = ("Показатель", "Значение", "Комментарий")
    rows = []
    for contract, group in sorted(by_contract.items(), key=lambda kv: kv[0].contract_number):
        enrolled = len(group)
        completed = [row for row in group if row["enrollment"].status.name == DONE_STATUS]
        excluded = [row for row in group if row["enrollment"].status.name == EXCLUDED_STATUS]
        active = [row for row in group if row["enrollment"].status.name in ACTIVE_STATUSES]
        grades = [g for row in group for g in row["grades"]]
        issued = sum(1 for row in group if any(d["send_date"] for d in row["documents"]))
        pending = sum(1 for row in group for d in row["documents"] if not d["send_date"])
        reasons = "; ".join(sorted({row["enrollment"].replace_reason for row in excluded
                                    if row["enrollment"].replace_reason})) or "причины не указаны"

        rows += [
            ["Договор", contract.contract_number,
             "заказчик %s, ИНН %s" % (contract.client.name, contract.client.inn)],
            ["Программы", "; ".join(sorted({row["enrollment"].cohort.program.title for row in group})),
             "потоки: %s" % ", ".join(sorted({row["enrollment"].cohort.name for row in group}))],
            ["Срок действия", "%s – %s" % (_fmt(contract.start_date), _fmt(contract.end_date)),
             "план набора: %d чел., факт: %d" % (contract.planned_listeners, enrolled)],
            ["Зачислено", enrolled, "выполнение плана: %s%%" % _pct(enrolled, contract.planned_listeners)],
            ["Завершили обучение", len(completed), "завершаемость: %s%%" % _pct(len(completed), enrolled)],
            ["Не завершили и причины", len(excluded),
             reasons if excluded else "исключённых нет; обучение продолжают %d" % len(active)],
            ["Средний балл", round(sum(grades) / len(grades), 2) if grades else None,
             "по всем закрытым модулям и итоговой аттестации"],
            ["Документов выдано", issued, "оформлено и ждёт выдачи: %d" % pending],
        ]
    return {"columns": columns, "rows": rows, "chart": None}


# =============================================== Р-Л1, Р-Л3 (кабинет слушателя)

@provider("report_l1")
def report_l1(request, sl):
    """Р-Л1 · Мой прогресс по программе: что пройдено, что осталось (запросы № 2, 6)."""
    enrollments, _ = scope_and_filter(request, sl)
    facts = enrich(enrollments, sl["as_of"])

    columns = ("Программа", "Модуль", "Часы", "Пройден", "Дата", "Оценка", "Остаток")
    rows = []
    for row in facts:
        e = row["enrollment"]
        modules = list(e.cohort.program.modules.order_by("seq_num"))
        for m in modules:
            result = row["module_results"].get(m.pk)
            closed = bool(result and result["status__name"] == "зачтено")
            rows.append([
                e.cohort.program.title,
                "%d. %s" % (m.seq_num, m.title),
                m.hours,
                "да" if closed else "нет",
                result["completion_date"] if (closed and result["completion_date"]) else None,
                result["grade"] if (closed and result["grade"] is not None) else None,
                0 if closed else m.hours,
            ])

    passed = sum(row["modules_passed"] for row in facts)
    total = sum(row["modules_total"] for row in facts)
    active = [row for row in facts if row["enrollment"].status.name in ACTIVE_STATUSES]
    lagging = [row for row in facts if row["lagging"]]
    if active:
        nearest = min(active, key=lambda r: r["enrollment"].cohort.end_date)
        until_end = (nearest["enrollment"].cohort.end_date - sl["as_of"]).days
        until_text = "%d дн. до окончания потока %s" % (until_end, nearest["enrollment"].cohort.name)
    else:
        until_text = "активных потоков нет"

    return {
        "columns": columns,
        "rows": rows,
        "kpi": [
            {"label": "Текущий этап", "value": facts[-1]["stage_label"] if facts else None},
            {"label": "Модулей пройдено", "value": "%d из %d" % (passed, total) if total else None},
            {"label": "Осталось модулей", "value": total - passed if total else None},
            {"label": "До окончания потока", "value": until_text},
        ],
        "chart": None,
        "note": ("Внимание: отставание от планового графика потока - "
                 + ", ".join("%s (%d из %d модулей)" % (row["enrollment"].cohort.name,
                                                        row["modules_passed"],
                                                        row["modules_total"])
                             for row in lagging)) if lagging
                else "Отставаний от планового графика потока нет",
    }


@provider("report_l3")
def report_l3(request, sl):
    """Р-Л3 · Мои документы о квалификации: статус оформления и выдачи."""
    enrollments, _ = scope_and_filter(request, sl)
    docs = (IssuedDocument.objects.filter(enrollment__in=enrollments)
            .select_related("enrollment__cohort__program")
            .order_by("issue_date"))
    if sl["doc_type"]:
        docs = docs.filter(doc_type=sl["doc_type"])

    columns = ("Программа", "Тип документа", "Номер", "Дата оформления", "Дата выдачи", "Статус")
    rows = [[
        doc.enrollment.cohort.program.title, doc.doc_type, doc.doc_number,
        doc.issue_date, doc.send_date,
        "выдан" if doc.send_date else "оформлен, ожидает выдачи",
    ] for doc in docs]
    return {"columns": columns, "rows": rows, "chart": None}


@provider("report_l2")
def report_l2(request, sl):
    """Р-Л2 · Мои результаты: оценки, посещаемость и история попыток (запрос № 6).

    Пересдачи хранятся отдельными строками `learning_results`, поэтому каждая
    попытка показывается своей строкой; итоговая аттестация добавляется
    отдельной строкой по зачислению.
    """
    enrollments, _ = scope_and_filter(request, sl)
    facts = enrich(enrollments, sl["as_of"])

    columns = ("Программа", "Модуль", "Оценка", "Посещаемость", "Попытка",
               "Дата сдачи", "Статус")
    rows = []
    for row in facts:
        e = row["enrollment"]
        module_of = {m.pk: m for m in e.cohort.program.modules.all()}
        for res in sorted(row["results"], key=lambda r: (r["module_id"], r["attempt"])):
            m = module_of.get(res["module_id"])
            rows.append([
                e.cohort.program.title,
                "%d. %s" % (m.seq_num, m.title) if m else "модуль id %s" % res["module_id"],
                res["grade"],
                res["attendance"],
                res["attempt"],
                res["completion_date"],
                res["status__name"],
            ])
        # отдельная строка об итоговой аттестации нужна только там, где аттестация
        # не является учебным модулем: иначе она дублировала бы строку модуля
        exam_module = any(m.title.strip().lower() == "итоговая аттестация" for m in module_of.values())
        if not exam_module:
            rows.append([
                e.cohort.program.title,
                "Итоговая аттестация",
                None,
                None,
                None,
                row["attest_date"],
                "зачтено" if "attested" in row["stages"] else "не зачтена",
            ])

    grades = [g for row in facts for g in row["grades"]]
    resold = sum(1 for row in facts for r in row["results"] if r["attempt"] > 1)
    return {
        "columns": columns,
        "rows": rows,
        "kpi": [
            {"label": "Зачтено модулей", "value": sum(
                1 for row in facts for r in row["module_results"].values()
                if r["status__name"] == "зачтено")},
            {"label": "Пересдач", "value": resold},
            {"label": "Средний балл", "value": round(sum(grades) / len(grades), 2) if grades else None},
            {"label": "Итоговая аттестация", "value": "зачтена" if any(
                "attested" in row["stages"] for row in facts) else "не зачтена"},
        ],
        "chart": None,
        "note": "справка о результатах формируется по всем попыткам, включая незачтённые",
    }


# ================================================== ведомость преподавателя

@provider("teacher_gradesheet")
def teacher_gradesheet(request, sl, cohort_pk=None):
    """Ведомость потока (предпросмотр) — выгрузка для сверки с менеджером."""
    cohort = Cohort.objects.filter(pk=cohort_pk).select_related("program", "teacher").first()
    if cohort is None:
        return {"columns": ("Слушатель",), "rows": [], "note": "поток не найден", "chart": None}
    enrollments, _ = scope_and_filter(request, sl, cohort_pk=cohort.pk)
    facts = enrich(enrollments, sl["as_of"])
    modules = list(cohort.program.modules.order_by("seq_num"))

    columns = tuple(["Слушатель"] +
                    ["Модуль %d" % m.seq_num for m in modules] +
                    ["Итоговая аттестация", "Подпись преподавателя"])
    rows = []
    for row in facts:
        seq_of = {m.pk: m.seq_num for m in modules}
        cells = {}
        for module_id, result in row["module_results"].items():
            seq = seq_of.get(module_id)
            if seq:
                mark = result["grade"] if result["grade"] is not None else "н/з"
                cells[seq] = "%s (%d поп.)" % (mark, result["attempt"]) if result["attempt"] > 1 else str(mark)
        rows.append(
            [row["enrollment"].listener.full_name] +
            [cells.get(m.seq_num) for m in modules] +
            ["зачтено" if "attested" in row["stages"] else "не зачтена", None])
    return {
        "columns": columns,
        "rows": rows,
        "note": "поток %s; программа %s; преподаватель %s" % (
            cohort.name, cohort.program.title,
            cohort.teacher.full_name if cohort.teacher else "не назначен"),
        "chart": None,
    }


# ================================================= журналы выпущенных форм

def _journal(request, sl):
    logs = ReportLog.objects.select_related("user", "form").order_by("-created_at")
    if sl["date_from"]:
        logs = logs.filter(created_at__date__gte=sl["date_from"])
    if sl["date_to"]:
        logs = logs.filter(created_at__date__lte=sl["date_to"])
    user = request.user
    if user_role(user) not in (MANAGER, ADMIN):
        logs = logs.filter(user_id=user.id)
    return list(logs[:500])


@provider("manager_reports")
def manager_reports(request, sl):
    """Экспорт отчётов и журнал выпущенных форм."""
    rows = [[log.created_at, log.user.username, log.report_type,
             log.form.title if log.form else form_title_of(log.report_type),
             log.params or "все данные", log.file_format]
            for log in _journal(request, sl)]
    return {"columns": ("Дата", "Пользователь", "Код формы", "Наименование",
                        "Параметры среза", "Формат"), "rows": rows, "chart": None}


@provider("admin_report_log")
def admin_report_log(request, sl):
    """Журнал сформированных отчётов в панели администратора."""
    rows = [[log.created_at, log.user.username,
             ROLE_TITLES.get(user_role(log.user), "—"), log.report_type,
             log.params or "все данные", log.file_format]
            for log in _journal(request, sl)]
    return {"columns": ("Дата/время", "Пользователь", "Роль", "Код формы", "Параметры",
                        "Формат"), "rows": rows, "chart": None}
