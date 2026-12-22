"""Модели подсистемы обучения: контингент, потоки, прогресс, результаты, документы.

Описание экранов и колонок отчётных форм — в core/registry.py; здесь только хранение
данных, из которых BI-модуль считает показатели (контрольные запросы п. 2.5.4).
"""
from django.db import models

from core.models import Status


class ImportBatch(models.Model):
    """Партия импорта списка слушателей из Excel (таблица import_batches).

    Требование задания — доступ к файловой системе и построчная проверка: файл
    сохраняется, результаты проверки хранятся для повторного просмотра.
    """

    file_name = models.CharField("Файл", max_length=255)
    cohort_id = models.IntegerField("Поток (id)")
    user = models.ForeignKey(
        "auth.User", verbose_name="Импортировал", on_delete=models.PROTECT,
        related_name="imports",
    )
    total_rows = models.PositiveIntegerField("Строк всего", default=0)
    ok_rows = models.PositiveIntegerField("Корректных", default=0)
    error_rows = models.PositiveIntegerField("С ошибками", default=0)
    report = models.CharField("Отчёт проверки", max_length=500, blank=True)
    created_at = models.DateTimeField("Дата импорта", auto_now_add=True)

    class Meta:
        db_table = "import_batches"
        ordering = ["-created_at"]
        verbose_name = "Партия импорта"
        verbose_name_plural = "Партии импорта"

    def __str__(self):
        return f"{self.file_name} — {self.ok_rows}/{self.total_rows}"

    @property
    def is_clean(self):
        """Импорт прошёл без ошибок — слушателей можно зачислять на поток."""
        return self.error_rows == 0 and self.total_rows > 0


class Teacher(models.Model):
    """Преподаватель (тьютор) образовательной платформы (teachers)."""

    full_name = models.CharField("ФИО", max_length=150)
    degree = models.CharField("Учёная степень", max_length=100, blank=True)
    position = models.CharField("Должность", max_length=100)
    email = models.EmailField("E-mail", blank=True)
    phone = models.CharField("Телефон", max_length=20, blank=True)

    class Meta:
        db_table = "teachers"
        ordering = ["full_name"]
        verbose_name = "Преподаватель"
        verbose_name_plural = "Преподаватели"

    def __str__(self):
        return self.full_name


class Listener(models.Model):
    """Сотрудник корпорации, направленный на обучение (listeners)."""

    full_name = models.CharField("ФИО", max_length=150)
    birth_date = models.DateField("Дата рождения")
    position = models.CharField("Должность", max_length=100)
    client = models.ForeignKey(
        "contracts.CorporateClient", verbose_name="Организация",
        on_delete=models.PROTECT, related_name="listeners",
    )
    email = models.EmailField("E-mail")
    phone = models.CharField("Телефон", max_length=20, blank=True)
    added_date = models.DateField("Добавлен в список")

    class Meta:
        db_table = "listeners"
        ordering = ["full_name"]
        verbose_name = "Слушатель"
        verbose_name_plural = "Слушатели"

    def __str__(self):
        return self.full_name


class Cohort(models.Model):
    """Поток (учебная группа) в разрезе программы и договора (cohorts)."""

    name = models.CharField("Название", max_length=100)
    program = models.ForeignKey(
        "catalog.Program", verbose_name="Программа", on_delete=models.PROTECT, related_name="cohorts"
    )
    contract = models.ForeignKey(
        "contracts.Contract", verbose_name="Договор", on_delete=models.PROTECT, related_name="cohorts"
    )
    teacher = models.ForeignKey(
        Teacher, verbose_name="Преподаватель", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="cohorts",
    )
    start_date = models.DateField("Начало")
    end_date = models.DateField("Окончание")
    planned_listeners = models.PositiveIntegerField("План")
    status = models.ForeignKey(
        Status, verbose_name="Статус", on_delete=models.PROTECT,
        limit_choices_to={"entity_type": "cohort"}, related_name="cohorts",
    )

    class Meta:
        db_table = "cohorts"
        ordering = ["name"]
        verbose_name = "Поток"
        verbose_name_plural = "Потоки"

    def __str__(self):
        return self.name


class Enrollment(models.Model):
    """Зачисление слушателя на поток (enrollments)."""

    listener = models.ForeignKey(
        Listener, verbose_name="Слушатель", on_delete=models.PROTECT, related_name="enrollments"
    )
    cohort = models.ForeignKey(
        Cohort, verbose_name="Поток", on_delete=models.PROTECT, related_name="enrollments"
    )
    enroll_date = models.DateField("Дата зачисления")
    status = models.ForeignKey(
        Status, verbose_name="Статус", on_delete=models.PROTECT,
        limit_choices_to={"entity_type": "enrollment"}, related_name="enrollments",
    )
    exclude_date = models.DateField("Дата исключения", null=True, blank=True)
    replace_reason = models.CharField("Причина замены", max_length=200, blank=True)

    class Meta:
        db_table = "enrollments"
        ordering = ["-enroll_date"]
        constraints = [
            models.UniqueConstraint(fields=["listener", "cohort"], name="uq_enroll"),
        ]
        verbose_name = "Зачисление"
        verbose_name_plural = "Зачисления"

    def __str__(self):
        return f"{self.listener} → {self.cohort}"


class ProgressEvent(models.Model):
    """Переход зачисления по этапу обучения (progress_events).

    Унифицированная модель этапов: enrolled, access_granted, started,
    module_passed, attested, document_issued — из неё считается воронка (запрос № 3)
    и текущий этап в формах Р-С1, Р-Л1.
    """

    STAGES = [
        ("enrolled", "зачислен"),
        ("access_granted", "доступ открыт"),
        ("started", "обучение начато"),
        ("module_passed", "модули пройдены"),
        ("attested", "аттестован"),
        ("document_issued", "документ выдан"),
    ]

    enrollment = models.ForeignKey(
        Enrollment, verbose_name="Зачисление", on_delete=models.CASCADE, related_name="progress_events"
    )
    stage = models.CharField("Этап", max_length=40, choices=STAGES)
    event_date = models.DateField("Дата события")
    user = models.ForeignKey(
        "auth.User", verbose_name="Автор события", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="progress_events",
    )
    note = models.CharField("Примечание", max_length=300, blank=True)

    class Meta:
        db_table = "progress_events"
        ordering = ["enrollment", "event_date"]
        verbose_name = "Событие прогресса"
        verbose_name_plural = "События прогресса"

    def __str__(self):
        return f"{self.enrollment_id}/{self.stage}"


class LearningResult(models.Model):
    """Результат по модулю; пересдача — отдельная строка (learning_results)."""

    enrollment = models.ForeignKey(
        Enrollment, verbose_name="Зачисление", on_delete=models.CASCADE, related_name="results"
    )
    module = models.ForeignKey(
        "catalog.Module", verbose_name="Модуль", on_delete=models.PROTECT, related_name="results"
    )
    attempt = models.PositiveSmallIntegerField("Попытка", default=1)
    grade = models.PositiveSmallIntegerField("Балл", null=True, blank=True)
    attendance = models.DecimalField("Посещаемость, %", max_digits=5, decimal_places=2,
                                     null=True, blank=True)
    completion_date = models.DateField("Дата закрытия", null=True, blank=True)
    status = models.ForeignKey(
        Status, verbose_name="Статус", on_delete=models.PROTECT,
        limit_choices_to={"entity_type": "result"}, related_name="results",
    )
    comment = models.CharField("Комментарий", max_length=500, blank=True)

    class Meta:
        db_table = "learning_results"
        ordering = ["enrollment", "module", "attempt"]
        constraints = [
            models.UniqueConstraint(fields=["enrollment", "module", "attempt"], name="uq_result"),
        ]
        verbose_name = "Результат обучения"
        verbose_name_plural = "Результаты обучения"

    def __str__(self):
        return f"{self.enrollment_id}/{self.module_id}·{self.attempt}"


class TeachingAssignment(models.Model):
    """Закрепление преподавателя за потоком/модулем (teaching_assignments)."""

    teacher = models.ForeignKey(
        Teacher, verbose_name="Преподаватель", on_delete=models.PROTECT, related_name="assignments"
    )
    cohort = models.ForeignKey(
        Cohort, verbose_name="Поток", on_delete=models.CASCADE, related_name="assignments"
    )
    module = models.ForeignKey(
        "catalog.Module", verbose_name="Модуль", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="assignments",
    )
    planned_hours = models.PositiveSmallIntegerField("Часы план")
    fact_hours = models.PositiveSmallIntegerField("Часы факт", default=0)
    period = models.CharField("Период (ГГГГ-ММ)", max_length=7, null=True, blank=True)

    class Meta:
        db_table = "teaching_assignments"
        ordering = ["teacher", "cohort"]
        verbose_name = "Назначение преподавателя"
        verbose_name_plural = "Назначения преподавателей"

    def __str__(self):
        return f"{self.teacher} — {self.cohort}"


class IssuedDocument(models.Model):
    """Выдаваемый документ о квалификации (issued_documents)."""

    DOC_TYPES = [
        ("удостоверение о повышении квалификации", "удостоверение о повышении квалификации"),
        ("диплом о профессиональной переподготовке", "диплом о профессиональной переподготовке"),
    ]

    enrollment = models.ForeignKey(
        Enrollment, verbose_name="Зачисление", on_delete=models.PROTECT, related_name="documents"
    )
    doc_type = models.CharField("Тип документа", max_length=40, choices=DOC_TYPES)
    doc_number = models.CharField("Номер", max_length=40, unique=True)
    issue_date = models.DateField("Дата оформления")
    send_date = models.DateField("Дата выдачи", null=True, blank=True)
    status = models.ForeignKey(
        Status, verbose_name="Статус", on_delete=models.PROTECT,
        limit_choices_to={"entity_type": "document"}, related_name="documents",
    )
    user = models.ForeignKey(
        "auth.User", verbose_name="Выдал", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="documents",
    )

    class Meta:
        db_table = "issued_documents"
        ordering = ["-issue_date"]
        verbose_name = "Выданный документ"
        verbose_name_plural = "Выданные документы"

    def __str__(self):
        return self.doc_number
