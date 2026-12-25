import re
from datetime import date, datetime, timedelta

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth

from accounts.models import client_of, listener_of, teacher_of
from bi.models import ReportForm, ReportLog
from catalog.models import Program
from core.models import News, Status
from core.registry import ADMIN, CLIENT, LISTENER, MANAGER, PAGES, ROLE_TITLES, TEACHER, user_role
from contracts.models import Contract, CorporateClient
from training.models import (
    Cohort,
    Enrollment,
    ImportBatch,
    IssuedDocument,
    LearningResult,
    Listener,
    ProgressEvent,
    Teacher,
    TeachingAssignment,
)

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
PK_PAGES = {"teacher_gradesheet", "manager_client_detail", "manager_contract_detail",
            "manager_cohort_detail", "client_contract_detail", "teacher_cohort",
            "teacher_results", "teacher_exam"}


def provider(key):
    def decorator(func):
        PROVIDERS[key] = func
        return func
    return decorator


def form_code_of(title):
    return title.split("·")[0].strip() if "·" in title else ""


def form_title_of(code):
    for spec in PAGES:
        if form_code_of(spec["title"]) == code:
            return spec["title"].split("·", 1)[1].strip()
    return "—"


def _as_date(value):
    for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except (AttributeError, TypeError, ValueError):
            continue
    return None


def parse_slice(request):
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
        "q": text("q"),
        "role": text("role"),
        "entity_type": text("entity_type"),
        "user": text("user"),
    }


def slice_text(sl, scope_note=""):
    parts = []
    if scope_note:
        parts.append(scope_note)
    for key, label in (("contract", "договор"), ("client", "заказчик"), ("program", "программа"),
                       ("cohort", "поток"), ("teacher", "преподаватель"),
                       ("doc_type", "тип документа"), ("year", "год"), ("period", "период"),
                       ("entity_type", "тип объекта"), ("role", "роль"), ("q", "поиск")):
        if sl.get(key):
            parts.append("%s: %s" % (label, sl[key]))
    if sl.get("date_from"):
        parts.append("дата с %s%s" % (
            sl["date_from"].strftime("%d.%m.%Y"),
            " по %s" % sl["date_to"].strftime("%d.%m.%Y") if sl.get("date_to") else ""))
    parts.append("дата отсечения: %s" % sl["as_of"].strftime("%d.%m.%Y"))
    return "; ".join(parts)


def scope_and_filter(request, sl, cohort_pk=None):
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


def enrich(enrollments, as_of):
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
        for row in rows:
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


@provider("report_m1")
def report_m1(request, sl):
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
    period = sl["period"] if re.fullmatch(r"\d{4}-\d{2}", sl["period"] or "") \
        else datetime.now().strftime("%Y-%m")
    assignments = TeachingAssignment.objects.filter(Q(period=period) | Q(period__isnull=True))
    if sl["teacher"]:
        assignments = assignments.filter(teacher__full_name=sl["teacher"])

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


@provider("report_c1")
def report_c1(request, sl):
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


@provider("report_l1")
def report_l1(request, sl):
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


@provider("teacher_gradesheet")
def teacher_gradesheet(request, sl, pk=None):
    cohort = Cohort.objects.filter(pk=pk).select_related("program", "teacher").first()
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
    rows = [[log.created_at, log.user.username, log.report_type,
             log.form.title if log.form else form_title_of(log.report_type),
             log.params or "все данные", log.file_format]
            for log in _journal(request, sl)]
    return {"columns": ("Дата", "Пользователь", "Код формы", "Наименование",
                        "Параметры среза", "Формат"), "rows": rows, "chart": None}


@provider("admin_report_log")
def admin_report_log(request, sl):
    rows = [[log.created_at, log.user.username,
             ROLE_TITLES.get(user_role(log.user), "—"), log.report_type,
             log.params or "все данные", log.file_format]
            for log in _journal(request, sl)]
    return {"columns": ("Дата/время", "Пользователь", "Роль", "Код формы", "Параметры",
                        "Формат"), "rows": rows, "chart": None}


def _group_by_contract(facts):
    by = {}
    for row in facts:
        by.setdefault(row["enrollment"].cohort.contract, []).append(row)
    return sorted(by.items(), key=lambda kv: kv[0].contract_number)


def _programs(group):
    return "; ".join(sorted({r["enrollment"].cohort.program.title for r in group}))


def _issued_count(group):
    return sum(1 for r in group for d in r["documents"] if d["send_date"])


def _period_range(qs, sl, field):
    if sl.get("date_from"):
        qs = qs.filter(**{field + "__gte": sl["date_from"]})
    if sl.get("date_to"):
        qs = qs.filter(**{field + "__lte": sl["date_to"]})
    return qs


@provider("manager_dashboard")
def manager_dashboard(request, sl):
    enrollments, _ = scope_and_filter(request, sl)
    facts = enrich(enrollments, sl["as_of"])
    columns = ("Договор", "Заказчик", "Программа", "План", "Зачислено", "На этапах",
               "Завершили", "%")
    rows = []
    for contract, group in _group_by_contract(facts):
        active = sum(1 for r in group if r["enrollment"].status.name in ACTIVE_STATUSES)
        completed = sum(1 for r in group if r["enrollment"].status.name == DONE_STATUS)
        rows.append([contract.contract_number, contract.client.name, _programs(group),
                     contract.planned_listeners, len(group), active, completed,
                     _pct(completed, len(group))])
    return {
        "columns": columns,
        "rows": rows,
        "kpi": [
            {"label": "Договоров в работе",
             "value": Contract.objects.filter(status__name="действует").count()},
            {"label": "Слушателей зачислено",
             "value": len({r["enrollment"].listener_id for r in facts})},
            {"label": "Завершили аттестацию", "value": sum(1 for r in facts if "attested" in r["stages"])},
            {"label": "Документов выдано", "value": _issued_count(facts)},
        ],
        "chart": _chart("Распределение слушателей по этапам обучения", "manager_dashboard",
                        _stage_counts(facts)),
        "note": "этап - последний зафиксированный на дату отсечения",
    }


@provider("manager_clients")
def manager_clients(request, sl):
    qs = CorporateClient.objects.annotate(contract_count=Count("contracts"))
    if sl["q"]:
        qs = qs.filter(Q(name__icontains=sl["q"]) | Q(inn__icontains=sl["q"]))
    rows = [[c.name, c.inn, c.industry, c.contact_person, c.contact_email, c.contract_count]
            for c in qs.order_by("name")]
    return {"columns": ("Наименование", "ИНН", "Отрасль", "Контактное лицо", "E-mail",
                        "Договоров"), "rows": rows, "chart": None}


@provider("manager_client_detail")
def manager_client_detail(request, sl, pk=None):
    client = CorporateClient.objects.filter(pk=pk).first()
    if client is None:
        return {"columns": ("Договор",), "rows": [], "chart": None, "note": "заказчик не найден"}
    enrollments, _ = scope_and_filter(request, sl)
    facts = [r for r in enrich(enrollments, sl["as_of"])
             if r["enrollment"].cohort.contract.client_id == client.id]
    columns = ("Договор", "Программа", "Срок", "План", "Зачислено", "Завершили", "Документы")
    rows = []
    for contract, group in _group_by_contract(facts):
        rows.append([contract.contract_number, _programs(group),
                     "%s – %s" % (_fmt(contract.start_date), _fmt(contract.end_date)),
                     contract.planned_listeners, len(group),
                     sum(1 for r in group if r["enrollment"].status.name == DONE_STATUS),
                     _issued_count(group)])
    return {
        "columns": columns,
        "rows": rows,
        "chart": None,
        "fields": [
            ("Наименование", client.name),
            ("ИНН / КПП", "%s / %s" % (client.inn, client.kpp or "—")),
            ("Отрасль", client.industry),
            ("Юридический адрес", client.legal_address),
            ("Контактное лицо", "%s, %s" % (client.contact_person, client.contact_email)),
            ("Договоров", client.contracts.count()),
            ("В системе с", client.reg_date),
        ],
        "note": "реквизиты организации, её договоры и контингент сотрудников",
    }


@provider("manager_contracts")
def manager_contracts(request, sl):
    qs = Contract.objects.select_related("client", "status").prefetch_related("cohorts__program")
    if sl["client"]:
        qs = qs.filter(client__name=sl["client"])
    if sl["program"]:
        qs = qs.filter(cohorts__program__code=sl["program"]).distinct()
    if sl["date_from"]:
        qs = qs.filter(end_date__gte=sl["date_from"], start_date__lte=sl["date_to"] or sl["date_from"])
    columns = ("Номер", "Заказчик", "Программа", "Дата начала", "Дата окончания",
               "План слушателей", "Сумма", "Статус", "Файл")
    rows = []
    for contract in qs.order_by("-sign_date"):
        codes = sorted({c.program.code for c in contract.cohorts.all()})
        rows.append([contract.contract_number, contract.client.name,
                     "; ".join(codes) or "потоки не назначены", contract.start_date,
                     contract.end_date, contract.planned_listeners,
                     float(contract.total_amount), contract.status.name,
                     contract.contract_file or None])
    return {"columns": columns, "rows": rows, "chart": None}


@provider("manager_contract_detail")
def manager_contract_detail(request, sl, pk=None):
    contract = Contract.objects.select_related("client", "status").filter(pk=pk).first()
    if contract is None:
        return {"columns": ("Поток",), "rows": [], "chart": None, "note": "договор не найден"}
    enrollments, _ = scope_and_filter(request, sl)
    facts = [r for r in enrich(enrollments, sl["as_of"])
             if r["enrollment"].cohort.contract_id == contract.id]
    by_cohort = {}
    for row in facts:
        by_cohort.setdefault(row["enrollment"].cohort, []).append(row)
    columns = ("Поток", "Программа", "Сроки", "План", "Факт", "Завершили", "Документы",
               "Отставание")
    rows = []
    for cohort, group in sorted(by_cohort.items(), key=lambda kv: kv[0].name):
        rows.append([cohort.name, cohort.program.title,
                     "%s – %s" % (_fmt(cohort.start_date), _fmt(cohort.end_date)),
                     cohort.planned_listeners, len(group),
                     sum(1 for r in group if r["enrollment"].status.name == DONE_STATUS),
                     _issued_count(group), sum(1 for r in group if r["lagging"])])
    enrolled = len(facts)
    completed = sum(1 for r in facts if r["enrollment"].status.name == DONE_STATUS)
    return {
        "columns": columns,
        "rows": rows,
        "kpi": [
            {"label": "План / факт набора",
             "value": "%d / %d" % (contract.planned_listeners, enrolled)},
            {"label": "Завершаемость", "value": "%s%%" % _pct(completed, enrolled)},
            {"label": "Отстающих", "value": sum(1 for r in facts if r["lagging"])},
            {"label": "Документов выдано", "value": _issued_count(facts)},
        ],
        "chart": _chart("Распределение слушателей договора по этапам", "manager_contract_detail",
                        _stage_counts(facts)),
        "fields": [
            ("Договор", contract.contract_number),
            ("Заказчик", contract.client.name),
            ("Подписан", contract.sign_date),
            ("Срок действия", "%s – %s" % (_fmt(contract.start_date), _fmt(contract.end_date))),
            ("Сумма", float(contract.total_amount)),
            ("Статус", contract.status.name),
            ("Примечание", contract.notes or None),
        ],
        "note": "договор как разрез отчётности: счета и оплаты в системе не ведутся",
    }


@provider("manager_cohorts")
def manager_cohorts(request, sl):
    qs = Cohort.objects.select_related("program", "contract", "teacher", "status")
    if sl["contract"]:
        qs = qs.filter(contract__contract_number=sl["contract"])
    if sl["program"]:
        qs = qs.filter(program__code=sl["program"])
    if sl["cohort"]:
        qs = qs.filter(name=sl["cohort"])
    counts = dict(Enrollment.objects.values_list("cohort_id").annotate(n=Count("id")))
    columns = ("Поток", "Договор", "Программа", "Преподаватель", "Начало", "Окончание",
               "План", "Факт", "Статус")
    rows = [[c.name, c.contract.contract_number, c.program.title,
             c.teacher.full_name if c.teacher else "не назначен",
             c.start_date, c.end_date, c.planned_listeners, counts.get(c.id, 0),
             c.status.name] for c in qs.order_by("name")]
    return {"columns": columns, "rows": rows, "chart": None}


@provider("manager_cohort_detail")
def manager_cohort_detail(request, sl, pk=None):
    cohort = Cohort.objects.select_related("program", "contract").filter(pk=pk).first()
    if cohort is None:
        return {"columns": ("Слушатель",), "rows": [], "chart": None, "note": "поток не найден"}
    enrollments, _ = scope_and_filter(request, sl, cohort_pk=cohort.id)
    facts = enrich(enrollments, sl["as_of"])
    columns = ("Слушатель", "Должность", "Текущий этап", "Модулей пройдено",
               "Последнее событие", "Аттестация", "Документ")
    rows = []
    for row in facts:
        e = row["enrollment"]
        rows.append([e.listener.full_name, e.listener.position, row["stage_label"],
                     "%d из %d" % (row["modules_passed"], row["modules_total"]),
                     row["last_event"],
                     "зачтена" if "attested" in row["stages"] else "не зачтена",
                     ", ".join(d["doc_number"] for d in row["documents"]) or None])
    return {
        "columns": columns,
        "rows": rows,
        "chart": _chart("Этапы обучения потока", "manager_cohort_detail", _stage_counts(facts)),
        "fields": [
            ("Поток", cohort.name),
            ("Программа", cohort.program.title),
            ("Договор", cohort.contract.contract_number),
            ("Сроки", "%s – %s" % (_fmt(cohort.start_date), _fmt(cohort.end_date))),
            ("План / факт", "%d / %d" % (cohort.planned_listeners, len(facts))),
        ],
        "note": "состав потока и движение по этапам на дату отсечения",
    }


@provider("manager_imports")
def manager_imports(request, sl):
    names = dict(Cohort.objects.values_list("id", "name"))
    rows = [[b.created_at, b.file_name, names.get(b.cohort_id, "поток удалён"),
             b.user.username, b.total_rows, b.ok_rows, b.error_rows]
            for b in ImportBatch.objects.select_related("user").order_by("-created_at")]
    return {"columns": ("Дата", "Файл", "Поток", "Пользователь", "Строк всего", "Корректно",
                        "Ошибки"), "rows": rows, "chart": None}


@provider("manager_assignments")
def manager_assignments(request, sl):
    qs = TeachingAssignment.objects.select_related("teacher", "cohort__program", "module")
    if sl["teacher"]:
        qs = qs.filter(teacher__full_name=sl["teacher"])
    if sl["cohort"]:
        qs = qs.filter(cohort__name=sl["cohort"])
    if sl["program"]:
        qs = qs.filter(cohort__program__code=sl["program"])
    period = sl["period"] if re.fullmatch(r"\d{4}-\d{2}", sl["period"] or "") else None
    if period:
        qs = qs.filter(Q(period=period) | Q(period__isnull=True))
    columns = ("Преподаватель", "Поток", "Модуль", "Период", "Часы план", "Часы факт")
    rows = [[a.teacher.full_name, a.cohort.name, a.module.title if a.module else "весь поток",
             a.period or "без периода", a.planned_hours, a.fact_hours]
            for a in qs.order_by("teacher__full_name", "cohort__name")]
    return {"columns": columns, "rows": rows, "chart": None,
            "note": "строки назначений - источник показателей формы Р-М3"}


@provider("client_dashboard")
def client_dashboard(request, sl):
    enrollments, _ = scope_and_filter(request, sl)
    facts = enrich(enrollments, sl["as_of"])
    columns = ("Договор", "Программа", "Срок", "Слушателей", "На этапе", "Завершили",
               "Документы")
    rows = []
    for contract, group in _group_by_contract(facts):
        rows.append([contract.contract_number, _programs(group),
                     "%s – %s" % (_fmt(contract.start_date), _fmt(contract.end_date)),
                     len(group),
                     sum(1 for r in group if r["enrollment"].status.name in ACTIVE_STATUSES),
                     sum(1 for r in group if r["enrollment"].status.name == DONE_STATUS),
                     _issued_count(group)])
    return {
        "columns": columns,
        "rows": rows,
        "kpi": [
            {"label": "Договоров", "value": len({r["enrollment"].cohort.contract_id for r in facts})},
            {"label": "Сотрудников обучается",
             "value": sum(1 for r in facts if r["enrollment"].status.name in ACTIVE_STATUSES)},
            {"label": "Завершили",
             "value": sum(1 for r in facts if r["enrollment"].status.name == DONE_STATUS)},
            {"label": "Документов выдано", "value": _issued_count(facts)},
        ],
        "chart": _chart("Этапы обучения сотрудников организации", "client_dashboard",
                        _stage_counts(facts)),
        "note": "видны данные только своей организации",
    }


@provider("client_contract_detail")
def client_contract_detail(request, sl, pk=None):
    contract = Contract.objects.select_related("client").filter(pk=pk).first()
    if contract is None:
        return {"columns": ("Поток",), "rows": [], "chart": None, "note": "договор не найден"}
    enrollments, _ = scope_and_filter(request, sl)
    facts = [r for r in enrich(enrollments, sl["as_of"])
             if r["enrollment"].cohort.contract_id == contract.id]
    by_cohort = {}
    for row in facts:
        by_cohort.setdefault(row["enrollment"].cohort, []).append(row)
    columns = ("Поток", "Программа", "Сроки", "Слушателей", "Завершили", "Документы")
    rows = [[cohort.name, cohort.program.title,
             "%s – %s" % (_fmt(cohort.start_date), _fmt(cohort.end_date)), len(group),
             sum(1 for r in group if r["enrollment"].status.name == DONE_STATUS),
             _issued_count(group)]
            for cohort, group in sorted(by_cohort.items(), key=lambda kv: kv[0].name)]
    return {
        "columns": columns, "rows": rows, "chart": None,
        "fields": [
            ("Договор", contract.contract_number),
            ("Заказчик", contract.client.name),
            ("Срок действия", "%s – %s" % (_fmt(contract.start_date), _fmt(contract.end_date))),
            ("План слушателей", contract.planned_listeners),
            ("Зачислено сотрудников", len(facts)),
        ],
        "note": "состав потоков и контингента по договору организации",
    }


@provider("listener_home")
def listener_home(request, sl):
    enrollments, _ = scope_and_filter(request, sl)
    facts = enrich(enrollments, sl["as_of"])
    columns = ("Контрольный срок", "Событие", "Статус")
    rows = []
    for row in facts:
        e = row["enrollment"]
        cohort = e.cohort
        modules = list(cohort.program.modules.order_by("seq_num")) or [None]
        rows.append([cohort.end_date,
                     "Окончание потока «%s» (%s)" % (cohort.name, cohort.program.title),
                     "завершено" if e.status.name == DONE_STATUS else e.status.name])
        span = max((cohort.end_date - cohort.start_date).days, 1)
        for m in modules:
            if m is None:
                continue
            res = row["module_results"].get(m.pk)
            if res and res["status__name"] == "зачтено":
                continue
            due = cohort.start_date + timedelta(days=span * m.seq_num // max(len(modules), 1))
            rows.append([due, "Модуль %d: %s" % (m.seq_num, m.title),
                         "просрочен" if due < sl["as_of"] else "планируется"])
        for d in row["documents"]:
            rows.append([d["send_date"] or d["issue_date"],
                         "Документ %s (%s)" % (d["doc_number"], d["doc_type"]),
                         "выдан" if d["send_date"] else "оформлен, ожидает выдачи"])
    rows.sort(key=lambda r: (r[0] is None, r[0]))
    passed = sum(r["modules_passed"] for r in facts)
    total = sum(r["modules_total"] for r in facts)
    active = [r for r in facts if r["enrollment"].status.name in ACTIVE_STATUSES]
    until = None
    if active:
        nearest = min(active, key=lambda r: r["enrollment"].cohort.end_date)
        until = (nearest["enrollment"].cohort.end_date - sl["as_of"]).days
    return {
        "columns": columns,
        "rows": rows[:12],
        "kpi": [
            {"label": "Текущий этап", "value": facts[-1]["stage_label"] if facts else None},
            {"label": "Модулей пройдено", "value": passed if facts else None},
            {"label": "Осталось модулей", "value": total - passed if facts else None},
            {"label": "До окончания потока", "value": "%d дн." % until if until is not None else None},
        ],
        "chart": None,
        "note": "контрольные сроки модулей распределены равномерно по срокам потока",
    }


@provider("listener_enrollments")
def listener_enrollments(request, sl):
    enrollments, _ = scope_and_filter(request, sl)
    rows = [[e.cohort.program.title, e.cohort.name, e.cohort.contract.contract_number,
             e.enroll_date, e.status.name]
            for e in sorted(enrollments, key=lambda e: (e.cohort.name, e.enroll_date))]
    return {"columns": ("Программа", "Поток", "Договор", "Дата зачисления", "Статус"),
            "rows": rows, "chart": None}


@provider("teacher_home")
def teacher_home(request, sl):
    teacher = teacher_of(request.user)
    qs = Cohort.objects.filter(teacher_id=teacher.id).select_related("program", "contract") \
        if teacher else Cohort.objects.none()
    if sl["cohort"]:
        qs = qs.filter(name=sl["cohort"])
    facts = enrich(list(scope_and_filter(request, sl)[0]), sl["as_of"])
    per_cohort = {}
    for row in facts:
        per_cohort.setdefault(row["enrollment"].cohort_id, []).append(row)
    columns = ("Поток", "Программа", "Договор", "Сроки", "Слушателей", "Не закрыто модулей")
    rows = []
    for cohort in qs.order_by("name"):
        group = per_cohort.get(cohort.id, [])
        rows.append([cohort.name, cohort.program.title, cohort.contract.contract_number,
                     "%s – %s" % (_fmt(cohort.start_date), _fmt(cohort.end_date)), len(group),
                     sum(r["modules_total"] - r["modules_passed"] for r in group)])
    return {"columns": columns, "rows": rows, "chart": None}


@provider("teacher_cohort")
def teacher_cohort(request, sl, pk=None):
    cohort = Cohort.objects.filter(pk=pk).select_related("program").first()
    if cohort is None:
        return {"columns": ("Слушатель",), "rows": [], "chart": None, "note": "поток не найден"}
    enrollments, _ = scope_and_filter(request, sl, cohort_pk=cohort.id)
    facts = enrich(enrollments, sl["as_of"])
    columns = ("Слушатель", "Должность", "E-mail", "Текущий этап", "Заданий проверено")
    rows = [[r["enrollment"].listener.full_name, r["enrollment"].listener.position,
             r["enrollment"].listener.email, r["stage_label"], len(r["results"])] for r in facts]
    return {"columns": columns, "rows": rows, "chart": None,
            "note": "контингент своего потока"}


@provider("teacher_results")
def teacher_results(request, sl, pk=None):
    cohort = Cohort.objects.filter(pk=pk).select_related("program").first()
    if cohort is None:
        return {"columns": ("Слушатель",), "rows": [], "chart": None, "note": "поток не найден"}
    enrollments, _ = scope_and_filter(request, sl, cohort_pk=cohort.id)
    facts = enrich(enrollments, sl["as_of"])
    modules = list(cohort.program.modules.order_by("seq_num"))
    columns = ("Слушатель", "Модуль", "Оценка", "Посещаемость", "Дата сдачи")
    rows = []
    for row in facts:
        for m in modules:
            res = row["module_results"].get(m.pk)
            rows.append([row["enrollment"].listener.full_name,
                         "%d. %s" % (m.seq_num, m.title),
                         res["grade"] if res else None,
                         res["attendance"] if res else None,
                         res["completion_date"] if res else None])
    return {"columns": columns, "rows": rows, "chart": None,
            "note": "показана последняя попытка по каждому модулю"}


@provider("teacher_exam")
def teacher_exam(request, sl, pk=None):
    cohort = Cohort.objects.filter(pk=pk).select_related("program").first()
    if cohort is None:
        return {"columns": ("Слушатель",), "rows": [], "chart": None, "note": "поток не найден"}
    enrollments, _ = scope_and_filter(request, sl, cohort_pk=cohort.id)
    facts = enrich(enrollments, sl["as_of"])
    exam = cohort.program.modules.filter(title__iexact="итоговая аттестация").first()
    columns = ("Слушатель", "Балл", "Попытка", "Дата", "Зачтено")
    rows = []
    for row in facts:
        res = row["module_results"].get(exam.id) if exam else None
        attempts = [r["attempt"] for r in row["results"]]
        rows.append([row["enrollment"].listener.full_name,
                     res["grade"] if res else row["avg_grade"],
                     res["attempt"] if res else (max(attempts) if attempts else None),
                     res["completion_date"] if res else row["attest_date"],
                     "да" if "attested" in row["stages"] else "нет"])
    return {"columns": columns, "rows": rows, "chart": None,
            "note": "пересдача оформляется новой строкой попытки"}


@provider("teacher_history")
def teacher_history(request, sl):
    teacher = teacher_of(request.user)
    qs = (LearningResult.objects
          .filter(enrollment__cohort__teacher_id=teacher.id)
          .select_related("enrollment__listener", "enrollment__cohort", "module")
          .order_by("-completion_date", "enrollment__cohort__name")) if teacher \
        else LearningResult.objects.none()
    if sl["cohort"]:
        qs = qs.filter(enrollment__cohort__name=sl["cohort"])
    qs = _period_range(qs, sl, "completion_date")
    columns = ("Дата ввода", "Поток", "Модуль", "Слушатель", "Оценка", "Попытка")
    rows = [[r.completion_date, r.enrollment.cohort.name,
             "%d. %s" % (r.module.seq_num, r.module.title),
             r.enrollment.listener.full_name, r.grade, r.attempt] for r in qs]
    return {"columns": columns, "rows": rows, "chart": None}


@provider("admin_users")
def admin_users(request, sl):
    from django.contrib.auth.models import User

    qs = User.objects.select_related("profile__client", "profile__listener").prefetch_related("groups")
    columns = ("ФИО", "E-mail", "Роль", "Организация", "Создан", "Активен")
    rows = []
    for u in qs.order_by("username"):
        role_title = ROLE_TITLES.get(user_role(u), "без роли")
        if sl["role"] and sl["role"] != role_title:
            continue
        org = None
        profile = getattr(u, "profile", None)
        if profile is not None:
            org = profile.client.name if profile.client_id else (
                profile.listener.client.name if profile.listener_id else None)
        rows.append([u.first_name or u.username, u.email or None, role_title, org,
                     u.date_joined, u.is_active])
    return {"columns": columns, "rows": rows, "chart": None}


@provider("admin_reference")
def admin_reference(request, sl):
    used = {}
    for model in (Contract, Cohort, Enrollment, LearningResult, IssuedDocument, Program):
        for sid in model.objects.values_list("status_id", flat=True):
            used[sid] = used.get(sid, 0) + 1
    qs = Status.objects.order_by("entity_type", "id")
    if sl["entity_type"]:
        qs = qs.filter(entity_type=sl["entity_type"])
    seq = {}
    columns = ("Тип объекта", "Наименование", "Порядок", "Используется")
    rows = []
    for st in qs:
        seq[st.entity_type] = seq.get(st.entity_type, 0) + 1
        rows.append([st.get_entity_type_display(), st.name, seq[st.entity_type],
                     "да (%d)" % used[st.id] if used.get(st.id) else "нет"])
    return {"columns": columns, "rows": rows, "chart": None}


@provider("admin_forms")
def admin_forms(request, sl):
    columns = ("Код", "Наименование", "Роль-потребитель", "Периодичность", "Форматы", "Активна")
    rows = [[f.form_code, f.title, f.get_role_code_display(), f.periodicity, f.formats,
             f.is_active] for f in ReportForm.objects.order_by("form_code")]
    return {"columns": columns, "rows": rows, "chart": None}


@provider("admin_news")
def admin_news(request, sl):
    columns = ("Заголовок", "Раздел", "Дата публикации", "Опубликована")
    rows = [[n.title, "Новости ИДО", n.published_at, n.is_published]
            for n in News.objects.order_by("-published_at")]
    return {"columns": columns, "rows": rows, "chart": None}
