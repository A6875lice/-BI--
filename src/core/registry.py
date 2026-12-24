# -*- coding: utf-8 -*-
"""Реестр страниц АИС «Аналитика ДПО».

Описание экранов системы (маршрут, роль, состав колонок, фильтры, источник данных)
сосредоточено в одном месте: оно питает urls.py приложений, боковые меню кабинетов
и шаблон-каркас page.html. Соответствует таблице 3.2 отчёта по практике и
перечню отчётных форм (таблица 1.4а ТЗ, ред. 3 от 12.12.2026).
"""

MANAGER = "manager"
CLIENT = "client"
TEACHER = "teacher"
LISTENER = "listener"
ADMIN = "admin"

ROLE_GROUPS = {
    MANAGER: "Менеджеры университета",
    CLIENT: "Представители корпораций",
    TEACHER: "Преподаватели",
    LISTENER: "Слушатели",
    ADMIN: "Администраторы ресурса",
}
ROLE_TITLES = {
    MANAGER: "Кабинет менеджера университета",
    CLIENT: "Кабинет корпорации-заказчика",
    TEACHER: "Кабинет преподавателя",
    LISTENER: "Кабинет слушателя",
    ADMIN: "Панель администратора ресурса",
}
# Первая страница личного кабинета роли — цель перенаправления после входа
CABINET_ENTRY = {
    MANAGER: "/manager/",
    CLIENT: "/client/",
    TEACHER: "/teacher/",
    LISTENER: "/listener/",
    ADMIN: "/manager/admin/users/",
    None: "/",
}

# Общие наборы фильтров отчётных форм (таблица 1.4а)
F_CLIENT = {"name": "client", "label": "Заказчик", "type": "select",
            "options": ["ООО «ОптТорг»", "АО «Север»"]}
F_PROGRAM = {"name": "program", "label": "Программа", "type": "select",
             "options": ["ПК-БУХ-72", "ПК-КАДР-60", "ПП-ЗАКУП-510"]}
F_COHORT = {"name": "cohort", "label": "Поток", "type": "select",
            "options": ["ОптТорг-2026-Осень", "Север-2026-Лето"]}
F_CONTRACT = {"name": "contract", "label": "Договор", "type": "select",
              "options": ["ДОГ-2026-001", "ДОГ-2026-002", "ДОГ-2026-003"]}
F_PERIOD = {"name": "period", "label": "Период", "type": "text", "placeholder": "01.09.2026 – 31.12.2026"}
F_DATE = {"name": "as_of", "label": "Дата отсечения", "type": "date"}


def page(key, app, path, name, role, kind, title, subtitle, columns=(), filters=(),
         kpi=(), source="", formats=(), note="", extra="", code=""):
    return {
        "key": key, "app": app, "path": path, "name": name, "role": role, "kind": kind,
        "title": title, "subtitle": subtitle, "columns": list(columns),
        "filters": list(filters), "kpi": list(kpi), "source": source,
        "formats": list(formats), "note": note, "extra": extra, "code": code,
    }


PAGES = [
    # ---------------- кабинет менеджера университета: ведение данных ----------------
    page("manager_dashboard", "contracts", "manager/", "manager_dashboard", MANAGER, "dashboard",
         "Сводный дашборд отчётности",
         "Контингент и этапы обучения по всем действующим договорам корпоративного обучения",
         kpi=[
             {"label": "Договоров в работе", "value": "—", "note": "contracts"},
             {"label": "Слушателей зачислено", "value": "—", "note": "enrollments"},
             {"label": "Завершили аттестацию", "value": "—", "note": "learning_results"},
             {"label": "Документов выдано", "value": "—", "note": "issued_documents"},
         ],
         columns=("Договор", "Заказчик", "Программа", "План", "Зачислено", "На этапах", "Завершили", "%"),
         source="contracts, cohorts, enrollments, progress_events",
         note="строки реестра договоров с индикатором этапа; KPI считаются запросами п. 2.5.4"),

    page("manager_clients", "contracts", "manager/clients/", "manager_clients", MANAGER, "list",
         "Корпоративные заказчики", "Справочник организаций-заказчиков (нормативно-справочное обеспечение)",
         columns=("Наименование", "ИНН", "Отрасль", "Контактное лицо", "E-mail", "Договоров"),
         filters=({"name": "q", "label": "Поиск", "type": "text", "placeholder": "наименование или ИНН"},),
         source="corporate_clients", note="карточка заказчика — страница manager/clients/<id>/"),

    page("manager_client_detail", "contracts", "manager/clients/<int:pk>/", "manager_client_detail",
         MANAGER, "detail", "Карточка заказчика",
         "Реквизиты организации, договоры и контингент сотрудников",
         columns=("Договор", "Программа", "Срок", "План", "Зачислено", "Завершили", "Документы"),
         source="corporate_clients → contracts → cohorts → enrollments",
         extra="requisites"),

    page("manager_contracts", "contracts", "manager/contracts/", "manager_contracts", MANAGER, "list",
         "Договоры (справочный разрез отчётности)",
         "Реестр договоров без ведения расчётов: номер, сроки, программа, план, сумма",
         columns=("Номер", "Заказчик", "Программа", "Дата начала", "Дата окончания", "План слушателей",
                  "Сумма", "Статус", "Файл"),
         filters=(F_CLIENT, F_PROGRAM, F_PERIOD),
         source="contracts", formats=("docx",),
         note="счета и оплаты в систему не вводятся (п. 1.7.3 ТЗ)"),

    page("manager_contract_detail", "contracts", "manager/contracts/<int:pk>/", "manager_contract_detail",
         MANAGER, "detail", "Карточка договора",
         "Детализация отчётного разреза: потоки, этапы обучения, выдаваемые документы",
         columns=("Поток", "Программа", "Сроки", "План", "Факт", "Завершили", "Документы", "Отставание"),
         kpi=[{"label": "План / факт набора", "value": "—"}, {"label": "Завершаемость", "value": "—"},
              {"label": "Отстающих", "value": "—"}, {"label": "Документов выдано", "value": "—"}],
         source="contracts, cohorts, enrollments, progress_events, issued_documents",
         formats=("docx", "xlsx"), extra="funnel"),

    page("manager_cohorts", "training", "manager/cohorts/", "manager_cohorts", MANAGER, "list",
         "Потоки (учебные группы)", "Группы слушателей в разрезе договора и программы",
         columns=("Поток", "Договор", "Программа", "Преподаватель", "Начало", "Окончание",
                  "План", "Факт", "Статус"),
         filters=(F_CONTRACT, F_PROGRAM, F_PERIOD), source="cohorts, teachers"),

    page("manager_cohort_detail", "training", "manager/cohorts/<int:pk>/", "manager_cohort_detail",
         MANAGER, "detail", "Поток: состав и прогресс",
         "Зачисленные слушатели, этап обучения, результаты, выданные документы",
         columns=("Слушатель", "Должность", "Текущий этап", "Модулей пройдено", "Последнее событие",
                  "Аттестация", "Документ"),
         filters=(F_DATE,), source="enrollments, progress_events, learning_results, issued_documents",
         formats=("xlsx",), extra="enroll"),

    page("manager_import", "training", "manager/import/", "manager_import", MANAGER, "input",
         "Импорт списка слушателей из Excel",
         "Загрузка файла по шаблону с построчной проверкой корректности (требование ИЗ: доступ к файловой системе)",
         source="listeners, enrollments, import_batches", extra="upload",
         note="шаблон: ФИО; дата рождения (ДД.ММ.ГГГГ); должность; e-mail; телефон"),

    page("manager_imports", "training", "manager/imports/", "manager_imports", MANAGER, "list",
         "История импортов", "Партии загруженных файлов и результаты построчной проверки",
         columns=("Дата", "Файл", "Поток", "Пользователь", "Строк всего", "Корректно", "Ошибки"),
         source="import_batches"),

    page("manager_assignments", "training", "manager/assignments/", "manager_assignments", MANAGER, "list",
         "Назначения преподавателей",
         "Закрепление преподавателя за потоком и модулями, плановые и фактические часы",
         columns=("Преподаватель", "Поток", "Модуль", "Период", "Часы план", "Часы факт"),
         filters=(F_PERIOD,), source="teaching_assignments", formats=("xlsx",),
         note="источник показателей формы Р-М3"),

    # ---------------- кабинет менеджера: отчётные формы Р-М1 … Р-М5 ----------------
    page("report_m1", "bi", "manager/progress/", "report_m1", MANAGER, "report",
         "Р-М1 · Сводный отчёт по договорам: контингент и этапы обучения",
         "Сколько слушателей находится на каждом из шести этапов; доля завершивших и отстающих",
         columns=("Договор", "Заказчик", "Программа", "Срок", "План", "Зачислено", "Зачислен",
                  "Доступ", "Обучение", "Модули", "Аттестация", "Документ выдан", "% завершаемости",
                  "Доля отстающих"),
         filters=(F_CLIENT, F_PROGRAM, F_COHORT, F_PERIOD, F_DATE),
         kpi=[{"label": "Зачислено", "value": "—"}, {"label": "Обучение идёт", "value": "—"},
              {"label": "Завершили аттестацию", "value": "—"}, {"label": "Документов выдано", "value": "—"}],
         source="contracts, cohorts, enrollments, progress_events, issued_documents (запросы № 3, 4, 7)",
         formats=("docx", "xlsx"), note="плановая периодичность: ежемесячно и по запросу"),

    page("report_m2", "bi", "manager/documents/", "report_m2", MANAGER, "report",
         "Р-М2 · Реестр выдаваемых документов о квалификации",
         "Кто получил документ, тип, номер, даты; отдельно — аттестация пройдена, документ не выдан",
         columns=("Слушатель", "Заказчик", "Программа", "Тип документа", "Номер", "Дата оформления",
                  "Дата выдачи", "Дней от аттестации", "Статус"),
         filters=({"name": "doc_type", "label": "Тип документа", "type": "select",
                   "options": ["удостоверение о повышении квалификации", "диплом о профессиональной переподготовке"]},
                  F_CLIENT, F_PROGRAM, F_PERIOD),
         source="issued_documents, enrollments, learning_results (запрос № 8а)",
         formats=("docx", "xlsx"), note="длительность этапа «выдача документа» считается здесь"),

    page("report_m3", "bi", "manager/load/", "report_m3", MANAGER, "report",
         "Р-М3 · Нагрузка преподавателей",
         "Часы, потоки и сопровождаемый контингент по преподавателям за период",
         columns=("Преподаватель", "Потоков", "Слушателей", "Часы план", "Часы факт",
                  "Часов на слушателя", "Отклонение от плана"),
         filters=({"name": "teacher", "label": "Преподаватель", "type": "select",
                   "options": ["Смирнова А.В.", "Кузнецов И.П."]}, F_PROGRAM, F_PERIOD),
         source="teaching_assignments, cohorts, enrollments (запрос № 8)",
         formats=("xlsx",), note="выгружается по запросу для передачи преподавателю"),

    page("report_m4", "bi", "manager/results/", "report_m4", MANAGER, "report",
         "Р-М4 · Ведомость результатов и итоговой аттестации",
         "Матрица «слушатель × модуль» и сводка по аттестации с историей попыток",
         columns=("Слушатель", "Модуль 1", "Модуль 2", "Модуль N", "Итоговая аттестация",
                  "Попыток", "Средний балл", "Дата закрытия"),
         filters=(F_CONTRACT, F_PROGRAM, F_COHORT, F_PERIOD),
         source="learning_results (attempt), modules, enrollments (запросы № 2, 6)",
         formats=("docx", "xlsx"), note="пересдачи хранятся отдельными строками attempt"),

    page("report_m5", "bi", "manager/trends/", "report_m5", MANAGER, "report",
         "Р-М5 · Динамика наборов и завершаемости",
         "Зачисления по месяцам, завершаемость и нагрузка по периодам набора",
         columns=("Месяц", "Зачислено", "Программ", "Заказчиков", "Завершаемость, %",
                  "Средний балл", "Часы преподавателей"),
         filters=(F_PROGRAM, F_CLIENT, {"name": "year", "label": "Год", "type": "text",
                                        "placeholder": "2026"}),
         source="enrollments, learning_results, teaching_assignments (запросы № 5, 9)",
         formats=("xlsx",), note="плановая периодичность: ежеквартально"),

    page("manager_reports", "bi", "manager/reports/", "manager_reports", MANAGER, "journal",
         "Экспорт отчётов и журнал выпущенных форм",
         "Формирование документов .docx/.xlsx по любой форме и история выпусков",
         columns=("Дата", "Пользователь", "Код формы", "Наименование", "Параметры среза", "Формат"),
         filters=(F_CONTRACT, F_PERIOD), source="report_log, report_forms", formats=("docx", "xlsx"),
         code="ЖУР"),

    # ---------------- кабинет корпорации-заказчика ----------------
    page("client_dashboard", "bi", "client/", "client_dashboard", CLIENT, "dashboard",
         "Дашборд организации", "Ход обучения сотрудников корпорации по договорам с Университетом",
         kpi=[{"label": "Договоров", "value": "—"}, {"label": "Сотрудников обучается", "value": "—"},
              {"label": "Завершили", "value": "—"}, {"label": "Документов выдано", "value": "—"}],
         columns=("Договор", "Программа", "Срок", "Слушателей", "На этапе", "Завершили", "Документы"),
         filters=(F_PROGRAM, F_PERIOD),
         source="contracts, enrollments, progress_events (фильтрация по client_id)",
         note="видны данные только своей организации (п. 2.5.4)"),

    page("client_contract_detail", "contracts", "client/contracts/<int:pk>/", "client_contract_detail",
         CLIENT, "detail", "Договор организации", "Состав потоков и контингента по договору",
         columns=("Поток", "Программа", "Сроки", "Слушателей", "Завершили", "Документы"),
         source="contracts, cohorts, enrollments"),

    page("report_c1", "bi", "client/staff/", "report_c1", CLIENT, "report",
         "Р-С1 · Ход обучения сотрудников",
         "Текущий этап каждого сотрудника, освоенные и незавершённые программы, признак отставания",
         columns=("Сотрудник", "Должность", "Программа", "Поток", "Текущий этап",
                  "Модулей пройдено", "% прогресса", "Статус программы", "Последнее событие", "Отставание"),
         filters=(F_CONTRACT, F_PROGRAM, F_COHORT),
         kpi=[{"label": "Всего сотрудников", "value": "—"}, {"label": "Активно обучаются", "value": "—"},
              {"label": "Завершили программы", "value": "—"}, {"label": "Отстающих", "value": "—"}],
         source="listeners, enrollments, progress_events, modules, learning_results",
         formats=("xlsx",), note="самообслуживание: без запроса менеджеру ИДО"),

    page("report_c2", "bi", "client/documents/", "report_c2", CLIENT, "report",
         "Р-С2 · Выданные документы о квалификации",
         "Реестр документов сотрудников организации для кадровой базы и сверки",
         columns=("Сотрудник", "Программа", "Тип документа", "Номер", "Дата выдачи"),
         filters=({"name": "doc_type", "label": "Тип документа", "type": "select",
                   "options": ["удостоверение о повышении квалификации",
                               "диплом о профессиональной переподготовке"]}, F_PERIOD),
         source="issued_documents, listeners", formats=("xlsx",)),

    page("report_c3", "bi", "client/closing/", "report_c3", CLIENT, "report",
         "Р-С3 · Сводный отчёт по договору к закрытию периода",
         "Итог обучения по договору: завершили, не завершили и причины, результаты, документы",
         columns=("Показатель", "Значение", "Комментарий"),
         filters=(F_CONTRACT,),
         source="contracts, enrollments, learning_results, issued_documents (запросы № 4, 7)",
         formats=("docx", "xlsx"), note="форма служит основанием акта выполненных работ"),

    # ---------------- кабинет слушателя ----------------
    page("listener_home", "training", "listener/", "listener_home", LISTENER, "dashboard",
         "Моя учёба", "Текущий этап, остаток программы и напоминания о контрольных сроках",
         kpi=[{"label": "Текущий этап", "value": "—"}, {"label": "Модулей пройдено", "value": "—"},
              {"label": "Осталось модулей", "value": "—"}, {"label": "До окончания потока", "value": "—"}],
         columns=("Контрольный срок", "Событие", "Статус"),
         source="enrollments, progress_events, cohorts", extra="reminders"),

    page("report_l1", "bi", "listener/progress/", "report_l1", LISTENER, "report",
         "Р-Л1 · Мой прогресс по программе",
         "Что пройдено по модулям, что осталось, предупреждение об отставании",
         columns=("Программа", "Модуль", "Часы", "Пройден", "Дата", "Оценка", "Остаток"),
         source="enrollments, progress_events, modules, cohorts", formats=("xlsx",),
         code="Р-Л1",
         note="предупреждение формируется при отставании от планового графика потока"),

    page("report_l2", "bi", "listener/results/", "report_l2", LISTENER, "report",
         "Р-Л2 · Мои результаты",
         "Оценки и посещаемость по модулям, итоговая аттестация, история попыток",
         columns=("Программа", "Модуль", "Оценка", "Посещаемость", "Попытка",
                  "Дата сдачи", "Статус"),
         source="learning_results, modules", formats=("docx",), code="Р-Л2",
         note="выгружается справка о результатах"),

    page("report_l3", "bi", "listener/documents/", "report_l3", LISTENER, "report",
         "Р-Л3 · Мои документы о квалификации",
         "Статус оформления и выдачи документа",
         columns=("Программа", "Тип документа", "Номер", "Дата оформления", "Дата выдачи", "Статус"),
         source="issued_documents, enrollments", formats=("xlsx",), code="Р-Л3"),

    page("listener_enrollments", "training", "listener/enrollments/", "listener_enrollments", LISTENER,
         "list", "Мои зачисления", "Справочная страница: все зачисления по всем программам",
         columns=("Программа", "Поток", "Договор", "Дата зачисления", "Статус"),
         source="enrollments, cohorts, contracts, programs"),

    # ---------------- кабинет преподавателя: только ввод ----------------
    page("teacher_home", "training", "teacher/", "teacher_home", TEACHER, "list",
         "Мои потоки", "Перечень закреплённых потоков и слушателей",
         columns=("Поток", "Программа", "Договор", "Сроки", "Слушателей", "Не закрыто модулей"),
         filters=(F_PERIOD,), source="teaching_assignments, cohorts, enrollments"),

    page("teacher_cohort", "training", "teacher/cohorts/<int:pk>/", "teacher_cohort", TEACHER, "detail",
         "Слушатели потока", "Контингент своего потока (персональные данные сокращены)",
         columns=("Слушатель", "Должность", "E-mail", "Текущий этап", "Заданий проверено"),
         source="enrollments, listeners, progress_events"),

    page("teacher_results", "training", "teacher/results/<int:pk>/", "teacher_results", TEACHER, "input",
         "Ввод результатов по модулям", "Единая форма вместо собственного журнала: оценка, посещаемость, дата",
         columns=("Слушатель", "Модуль", "Оценка", "Посещаемость", "Дата сдачи"),
         source="learning_results, modules, enrollments",
         note="отчётных форм у роли нет; сведения о нагрузке формирует менеджер (Р-М3)"),

    page("teacher_exam", "training", "teacher/exam/<int:pk>/", "teacher_exam", TEACHER, "input",
         "Ведомость итоговой аттестации", "Ввод результатов аттестации; пересдача — новая попытка",
         columns=("Слушатель", "Балл", "Попытка", "Дата", "Зачтено"),
         source="learning_results (attempt)", formats=("xlsx",)),

    page("teacher_history", "training", "teacher/history/", "teacher_history", TEACHER, "list",
         "История введённых результатов", "Контроль собственного ввода за период",
         columns=("Дата ввода", "Поток", "Модуль", "Слушатель", "Оценка", "Попытка"),
         filters=(F_COHORT, F_PERIOD), source="learning_results"),

    page("teacher_gradesheet", "training", "teacher/gradesheet/<int:pk>/", "teacher_gradesheet", TEACHER,
         "report", "Ведомость потока (предпросмотр)", "Заполненная ведомость для сверки с менеджером",
         columns=("Слушатель", "Модуль 1", "Модуль 2", "Итоговая аттестация", "Подпись преподавателя"),
         source="learning_results, modules, enrollments", formats=("xlsx",), code="ВЕД"),

    # ---------------- панель администратора ----------------
    page("admin_users", "accounts", "manager/admin/users/", "admin_users", ADMIN, "list",
         "Пользователи и роли", "Создание учётных записей, назначение ролей, блокировка",
         columns=("ФИО", "E-mail", "Роль", "Организация", "Создан", "Активен"),
         filters=({"name": "role", "label": "Роль", "type": "select",
                   "options": list(ROLE_TITLES.values())},),
         source="users, roles", extra="user_actions"),

    page("admin_reference", "core", "manager/admin/reference/", "admin_reference", ADMIN, "list",
         "Нормативно-справочные таблицы",
         "Справочник статусов по типам объектов и справочник типов документов",
         columns=("Тип объекта", "Наименование", "Порядок", "Используется"),
         filters=({"name": "entity_type", "label": "Тип объекта", "type": "select",
                   "options": ["contract", "cohort", "enrollment", "result", "document",
                               "program", "document_type"]},),
         source="statuses", extra="ref_add"),

    page("admin_forms", "bi", "manager/admin/forms/", "admin_forms", ADMIN, "list",
         "Справочник отчётных форм",
         "Каталог форм: код, потребитель, периодичность, форматы выгрузки",
         columns=("Код", "Наименование", "Роль-потребитель", "Периодичность", "Форматы", "Активна"),
         source="report_forms", note="меню кабинетов и журнал строятся по этому справочнику"),

    page("admin_report_log", "bi", "manager/admin/report-log/", "admin_report_log", ADMIN, "journal",
         "Журнал сформированных отчётов", "Кто, когда и с какими параметрами выпускал отчёт",
         columns=("Дата/время", "Пользователь", "Роль", "Код формы", "Параметры", "Формат"),
         filters=(F_PERIOD, {"name": "user", "label": "Пользователь", "type": "text"}),
         source="report_log, report_forms", formats=("xlsx",), code="ЖУР-АДМ"),

    page("admin_news", "core", "manager/admin/news/", "admin_news", ADMIN, "list",
         "Контент публичного сайта", "Новости и материалы разделов, выводимых без авторизации",
         columns=("Заголовок", "Раздел", "Дата публикации", "Опубликована"),
         source="news", extra="news_add"),

    page("admin_backup", "core", "manager/admin/backup/", "admin_backup", ADMIN, "input",
         "Резервное копирование базы данных", "Выгрузка дампа средствами подсистемы администрирования",
         source="db.sqlite3 / mysqldump", extra="backup"),
]


def pages_of_app(app):
    return [p for p in PAGES if p["app"] == app]


def user_role(user):
    """Роль пользователя по группе Django; суперпользователь — администратор ресурса."""
    if not getattr(user, "is_authenticated", False):
        return None
    if user.is_superuser:
        return ADMIN
    for role, group in ROLE_GROUPS.items():
        if user.groups.filter(name=group).exists():
            return role
    return None


def pages_of_role(role):
    return [p for p in PAGES if p["role"] == role]


def menu_of_role(role):
    """Пункты бокового меню кабинета: отчётные формы и ведение по своей роли."""
    return [("/" + p["path"].replace("<int:pk>", "1"), p["title"]) for p in pages_of_role(role)]


BY_KEY = {p["key"]: p for p in PAGES}
