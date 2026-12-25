from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import connection, transaction

from accounts.models import UserProfile
from bi.models import ReportForm
from catalog.models import Module, Program
from contracts.models import Contract, CorporateClient
from core.models import CorporateRequest, Status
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

STATUSES = {
    "contract": ["проект", "действует", "закрыт"],
    "cohort": ["набор", "идёт обучение", "завершён"],
    "enrollment": ["зачислен", "обучается", "завершил", "исключён"],
    "result": ["зачтено", "не зачтено"],
    "document": ["оформлен", "выдан"],
}

CLIENTS = [
    ("ООО «ОптТорг»", "7701234567", "770101001", "оптовая торговля",
     "г. Москва, ул. Складская, 1", "Петров И.В.", "client@opttorg.ru",
     "+7 495 000-01-01", date(2026, 11, 20)),
    ("АО «Север»", "7702345678", "770201001", "производство",
     "г. Москва, ш. Энтузиастов, 5", "Сидорова Е.А.", "client@sever.ru",
     "+7 495 000-02-02", date(2026, 11, 25)),
    ("ООО «СтройБаза»", "7703456789", "770301001", "строительство",
     "г. Химки, ул. Заводская, 12", "Крылов А.С.", "client@stroybaza.ru",
     "", date(2026, 12, 1)),
]

TEACHERS = [
    ("Смирнова А.В.", "к.э.н.", "доцент", "smirnova@muiv.ru", "+7 495 000-11-11"),
    ("Кузнецов И.П.", "", "преподаватель", "kuznetsov@muiv.ru", "+7 495 000-11-12"),
]

LISTENERS = [
    ("Иванова Мария Сергеевна", date(1985, 4, 12), "главный бухгалтер", 0, "ivanova@opttorg.ru", date(2026, 11, 21)),
    ("Петров Алексей Николаевич", date(1990, 9, 3), "менеджер по закупкам", 0, "petrov@opttorg.ru", date(2026, 11, 21)),
    ("Сидорова Елена Викторовна", date(1988, 1, 27), "специалист по кадровому делопроизводству", 0, "sidorova@opttorg.ru", date(2026, 11, 21)),
    ("Кузнецов Дмитрий Андреевич", date(1992, 6, 14), "кладовщик", 0, "kuznetsov.d@opttorg.ru", date(2026, 11, 22)),
    ("Смирнова Ольга Павловна", date(1983, 11, 8), "экономист", 0, "smirnova.o@opttorg.ru", date(2026, 11, 22)),
    ("Волков Сергей Иванович", date(1994, 2, 19), "менеджер по продажам", 0, "volkov@opttorg.ru", date(2026, 11, 23)),
    ("Морозова Анна Дмитриевна", date(1987, 7, 30), "инспектор кадров", 1, "morozova@sever.ru", date(2026, 11, 26)),
    ("Новиков Павел Олегович", date(1991, 3, 11), "юрисконсульт", 1, "novikov@sever.ru", date(2026, 11, 26)),
    ("Фёдорова Ирина Аркадьевна", date(1986, 12, 2), "бухгалтер", 1, "fedorova@sever.ru", date(2026, 11, 27)),
    ("Захаров Игорь Михайлович", date(1993, 8, 21), "специалист по логистике", 1, "zaharov@sever.ru", date(2026, 11, 27)),
]

CONTRACTS = [
    ("ДОГ-2026-001", 0, date(2026, 11, 24), date(2026, 12, 1), date(2027, 3, 1),
     Decimal("240000.00"), 6, "действует", "заявка №1, бухгалтерия"),
    ("ДОГ-2026-002", 0, date(2026, 11, 26), date(2026, 12, 5), date(2027, 5, 10),
     Decimal("360000.00"), 3, "действует", "переподготовка отдела закупок"),
    ("ДОГ-2026-003", 1, date(2026, 11, 28), date(2026, 12, 10), date(2027, 2, 20),
     Decimal("54000.00"), 4, "действует", ""),
]

COHORTS = [
    ("ОптТорг-2026-Осень", "ПК-БУХ-72", 0, 0, 6, "идёт обучение"),
    ("ОптТорг-2026-Зима", "ПП-ЗАКУП-510", 1, 1, 3, "набор"),
    ("Север-2026-Лето", "ПК-КАДР-60", 2, 0, 4, "идёт обучение"),
]

STAGE_ORDER = [s[0] for s in ProgressEvent.STAGES]

ENROLLMENTS = [
    (0, 0, date(2026, 11, 25), "завершил", 5, [(5, 1), (4, 1), (5, 1)], "выдан"),
    (1, 0, date(2026, 11, 25), "завершил", 4, [(4, 1), (4, 1), (3, 1)], "оформлен"),
    (2, 0, date(2026, 11, 26), "обучается", 3, [(4, 1), (3, 1), None], None),
    (3, 0, date(2026, 11, 26), "зачислен", 0, [], None),
    (4, 0, date(2026, 11, 27), "обучается", 2, [(3, 1), None, None], None),
    (5, 1, date(2026, 12, 1), "обучается", 3, [(4, 1), (2, 1), (4, 2), None, None], None),
    (1, 1, date(2026, 12, 1), "завершил", 5, [(5, 1), (5, 1), (4, 1), (4, 1), (5, 1)], "выдан"),
    (3, 1, date(2026, 12, 2), "исключён", 1, [], None),
    (6, 2, date(2026, 12, 3), "завершил", 5, [(4, 1), (5, 1)], "выдан"),
    (7, 2, date(2026, 12, 3), "обучается", 3, [(4, 1), None], None),
    (8, 2, date(2026, 12, 4), "зачислен", 0, [], None),
    (9, 2, date(2026, 12, 4), "обучается", 4, [(3, 1), (3, 2)], "оформлен"),
]

ASSIGNMENTS = [
    (0, 0, 120, 96, "2026-12"),
    (0, 2, 60, 48, "2026-12"),
    (1, 1, 510, 260, "2026-12"),
    (0, 1, 40, 0, None),
]

USER_BINDINGS = [
    ("client@opttorg.ru", 0, None, None),
    ("CORP", 0, None, None),
    ("teacher@muiv.ru", None, 0, None),
    ("TEACH", None, 0, None),
    ("listener@opttorg.ru", None, None, 1),
    ("STUD", None, None, 0),
]

REPORT_FORMS = [
    ("Р-М1", "Сводный отчёт по договорам: контингент и этапы обучения", "manager",
     "ежемесячно и по запросу", ".xlsx, .docx"),
    ("Р-М2", "Реестр выдаваемых документов о квалификации", "manager",
     "по запросу", ".xlsx, .docx"),
    ("Р-М3", "Нагрузка преподавателей", "manager", "ежемесячно", ".xlsx"),
    ("Р-М4", "Ведомость результатов и итоговой аттестации", "manager",
     "по завершении потока", ".xlsx, .docx"),
    ("Р-М5", "Динамика наборов и завершаемости", "manager", "ежеквартально", ".xlsx"),
    ("Р-С1", "Ход обучения сотрудников", "client", "в любой момент", ".xlsx"),
    ("Р-С2", "Выданные документы о квалификации", "client", "по запросу", ".xlsx"),
    ("Р-С3", "Сводный отчёт по договору к закрытию периода", "client",
     "по окончании потока", ".docx, .xlsx"),
    ("Р-Л1", "Мой прогресс по программе", "listener", "в любой момент", "экран, .xlsx"),
    ("Р-Л2", "Мои результаты", "listener", "по запросу", ".docx"),
    ("Р-Л3", "Мои документы о квалификации", "listener", "в любой момент", "экран, .xlsx"),
]

IMPORT_BATCHES = [
    ("штат_ОптТорг_осень.xlsx", 0, 6, 6, 0, "проверка пройдена"),
    ("штат_Север_лето.xlsx", 2, 5, 4, 1,
     "строка 3: e-mail без символа @; строка 5: дата рождения не в формате ДД.ММ.ГГГГ"),
]

REQUESTS = [
    ("ООО «Ромашка»", "7704567890", "Гаврилова М.Н.", "romashka@example.ru",
     "+7 495 000-03-03", "ПК-БУХ-72", "три бухгалтера, старт с февраля", False),
    ("АО «Горизонт»", "7705678901", "Тарасов П.И.", "gorizont@example.ru",
     "", "ПП-ЗАКУП-510", "отдел закупок, список приложен к заявке", True),
]


class Command(BaseCommand):
    help = "Заполняет таблицы демонстрационными данными (контрольные запросы п. 2.5.4)."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true",
                            help="пересоздать демонстрационные данные, удалив прежние")

    @transaction.atomic
    def handle(self, *args, **opts):
        if CorporateClient.objects.exists() and not opts["force"]:
            self.stdout.write("Данные уже загружены — обновляю привязки учётных записей "
                              "и справочник форм.")
            self._bind_users(list(CorporateClient.objects.order_by("id")),
                             list(Teacher.objects.order_by("id")),
                             list(Listener.objects.order_by("id")))
            self._seed_report_forms()
            self._seed_batches_and_requests()
            return
        if opts["force"]:
            for model in (IssuedDocument, LearningResult, ProgressEvent, Enrollment,
                          TeachingAssignment, Cohort, Listener, Contract, CorporateClient, Teacher,
                          ImportBatch, CorporateRequest):
                model.objects.all().delete()
            UserProfile.objects.all().delete()
            if connection.vendor == "sqlite":
                with connection.cursor() as cur:
                    cur.execute(
                        "DELETE FROM sqlite_sequence WHERE name IN ("
                        "'corporate_clients','contracts','teachers','listeners','cohorts',"
                        "'enrollments','progress_events','learning_results',"
                        "'teaching_assignments','issued_documents')")

        status = {}
        for entity, names in STATUSES.items():
            for name in names:
                status[name] = Status.objects.get_or_create(entity_type=entity, name=name)[0]

        clients = [CorporateClient.objects.create(
            name=n, inn=inn, kpp=kpp, industry=ind, legal_address=adr,
            contact_person=cp, contact_email=ce, contact_phone=ph, reg_date=rd)
            for n, inn, kpp, ind, adr, cp, ce, ph, rd in CLIENTS]
        teachers = [Teacher.objects.create(full_name=f, degree=d, position=p, email=e, phone=ph)
                    for f, d, p, e, ph in TEACHERS]
        contracts = [Contract.objects.create(
            contract_number=num, client=clients[ci], sign_date=sd, start_date=st, end_date=en,
            total_amount=amount, planned_listeners=pl, status=status[stt], notes=note)
            for num, ci, sd, st, en, amount, pl, stt, note in CONTRACTS]
        listeners = [Listener.objects.create(
            full_name=f, birth_date=bd, position=pos, client=clients[ci], email=em,
            phone="+7 900 000-00-%02d" % (i + 1), added_date=ad)
            for i, (f, bd, pos, ci, em, ad) in enumerate(LISTENERS)]

        cohorts = []
        for name, prog_code, ci, ti, planned, stt in COHORTS:
            program = Program.objects.get(code=prog_code)
            cohorts.append(Cohort.objects.create(
                name=name, program=program, contract=contracts[ci], teacher=teachers[ti],
                start_date=contracts[ci].start_date, end_date=contracts[ci].end_date,
                planned_listeners=planned, status=status[stt]))

        manager = User.objects.filter(username="manager@muiv.ru").first()
        tutor = User.objects.filter(username="TEACH").first()

        for li, co, ed, en_status, stage, marks, doc in ENROLLMENTS:
            enrollment = Enrollment.objects.create(
                listener=listeners[li], cohort=cohorts[co], enroll_date=ed,
                status=status[en_status],
                exclude_date=ed + timedelta(days=20) if en_status == "исключён" else None,
                replace_reason="отозван приказом организации" if en_status == "исключён" else "")
            for step in range(stage + 1):
                ProgressEvent.objects.create(
                    enrollment=enrollment, stage=STAGE_ORDER[step],
                    event_date=ed + timedelta(days=4 * step),
                    user=manager if step == 0 else tutor,
                    note="импорт списка" if step == 0 else "")
            modules = list(Module.objects.filter(program=cohorts[co].program).order_by("seq_num"))
            for idx, mark in enumerate(marks[:len(modules)]):
                if mark is None:
                    continue
                grade, attempt = mark
                LearningResult.objects.create(
                    enrollment=enrollment, module=modules[idx], attempt=attempt,
                    grade=grade, attendance=Decimal("92.50"),
                    completion_date=ed + timedelta(days=3 * (idx + 1)),
                    status=status["зачтено" if grade >= 3 else "не зачтено"],
                    comment="пересдача" if attempt > 1 else "")
            if doc:
                IssuedDocument.objects.create(
                    enrollment=enrollment,
                    doc_type=("диплом о профессиональной переподготовке"
                              if cohorts[co].program.code.startswith("ПП")
                              else "удостоверение о повышении квалификации"),
                    doc_number="ДОК-%04d" % enrollment.id,
                    issue_date=date(2026, 12, 21),
                    send_date=date(2026, 12, 22) if doc == "выдан" else None,
                    status=status[doc], user=manager)

        for ti, co, planned, fact, period in ASSIGNMENTS:
            TeachingAssignment.objects.create(
                teacher=teachers[ti], cohort=cohorts[co], planned_hours=planned,
                fact_hours=fact, period=period)

        profiles = self._bind_users(clients, teachers, listeners)
        forms = self._seed_report_forms()
        extra = self._seed_batches_and_requests()

        counts = {
            "corporate_clients": CorporateClient.objects.count(),
            "contracts": Contract.objects.count(),
            "teachers": Teacher.objects.count(),
            "listeners": Listener.objects.count(),
            "cohorts": Cohort.objects.count(),
            "enrollments": Enrollment.objects.count(),
            "progress_events": ProgressEvent.objects.count(),
            "learning_results": LearningResult.objects.count(),
            "teaching_assignments": TeachingAssignment.objects.count(),
            "issued_documents": IssuedDocument.objects.count(),
            "user_profiles": UserProfile.objects.count(),
            "report_forms": ReportForm.objects.count(),
            "import_batches": ImportBatch.objects.count(),
            "corporate_requests": CorporateRequest.objects.count(),
        }
        self.stdout.write("Загружено: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
        self.stdout.write("Всего записей: %d" % sum(counts.values()))

    def _bind_users(self, clients, teachers, listeners):
        from django.contrib.auth.models import User

        def pick(items, index):
            return items[index] if index is not None and index < len(items) else None

        bound = 0
        for username, client_idx, teacher_idx, listener_idx in USER_BINDINGS:
            user = User.objects.filter(username=username).first()
            if user is None:
                continue
            UserProfile.objects.update_or_create(
                user=user,
                defaults={
                    "client": pick(clients, client_idx),
                    "teacher": pick(teachers, teacher_idx),
                    "listener": pick(listeners, listener_idx),
                },
            )
            bound += 1
        return bound

    def _seed_report_forms(self):
        for code, title, role, periodicity, formats in REPORT_FORMS:
            ReportForm.objects.update_or_create(
                form_code=code,
                defaults={"title": title, "role_code": role, "periodicity": periodicity,
                          "formats": formats},
            )
        return ReportForm.objects.count()

    def _seed_batches_and_requests(self):
        from django.contrib.auth.models import User

        manager = User.objects.filter(username="manager@muiv.ru").first()
        cohort_ids = list(Cohort.objects.order_by("id").values_list("id", flat=True))
        if manager and cohort_ids:
            for file_name, cohort_idx, total, ok, errors, report in IMPORT_BATCHES:
                if cohort_idx >= len(cohort_ids):
                    continue
                ImportBatch.objects.get_or_create(
                    file_name=file_name,
                    defaults={"cohort_id": cohort_ids[cohort_idx], "user": manager,
                              "total_rows": total, "ok_rows": ok, "error_rows": errors,
                              "report": report},
                )
        for org, inn, person, email, phone, program, comment, processed in REQUESTS:
            prog = Program.objects.filter(code=program).first()
            if prog is None:
                continue
            CorporateRequest.objects.get_or_create(
                organization=org, inn=inn,
                defaults={"contact_person": person, "email": email, "phone": phone,
                          "program": prog, "comment": comment, "is_processed": processed},
            )
        return ImportBatch.objects.count() + CorporateRequest.objects.count()
