"""Модели общих подсистем: справочник статусов, новости сайта, обращения."""
from django.db import models


class Status(models.Model):
    """Единый справочник статусов объектов процесса (п. 2.5.4, таблица statuses)."""

    ENTITY_CHOICES = [
        ("contract", "Договор"),
        ("cohort", "Поток"),
        ("enrollment", "Зачисление"),
        ("result", "Результат"),
        ("document", "Выдаваемый документ"),
        ("program", "Программа"),
    ]

    entity_type = models.CharField("Тип объекта", max_length=30, choices=ENTITY_CHOICES)
    name = models.CharField("Статус", max_length=50)

    class Meta:
        db_table = "statuses"
        constraints = [
            models.UniqueConstraint(fields=["entity_type", "name"], name="uq_status"),
        ]
        verbose_name = "Статус"
        verbose_name_plural = "Статусы"

    def __str__(self):
        return f"{self.get_entity_type_display()}: {self.name}"


class News(models.Model):
    """Новостная лента публичного сайта (управляется администратором)."""

    title = models.CharField("Заголовок", max_length=200)
    short_description = models.CharField("Краткое описание", max_length=300, blank=True)
    body = models.TextField("Текст новости")
    published_at = models.DateField("Дата публикации")
    is_published = models.BooleanField("Опубликована", default=True)
    created_at = models.DateTimeField("Создана", auto_now_add=True)

    class Meta:
        db_table = "news"
        ordering = ["-published_at"]
        verbose_name = "Новость"
        verbose_name_plural = "Новости"

    def __str__(self):
        return self.title


class FeedbackMessage(models.Model):
    """Обращение через форму обратной связи на публичном сайте."""

    name = models.CharField("Имя", max_length=100)
    email = models.EmailField("E-mail")
    phone = models.CharField("Номер телефона", max_length=20, blank=True)
    subject = models.CharField("Тема", max_length=150)
    message = models.TextField("Сообщение")
    created_at = models.DateTimeField("Получено", auto_now_add=True)
    is_processed = models.BooleanField("Обработано", default=False)

    class Meta:
        db_table = "feedback_messages"
        ordering = ["-created_at"]
        verbose_name = "Обращение (обратная связь)"
        verbose_name_plural = "Обращения (обратная связь)"

    def __str__(self):
        return f"{self.subject} ({self.email})"


class CorporateRequest(models.Model):
    """Заявка корпорации на обучение сотрудников (вход процесса, этап 1 TO BE)."""

    organization = models.CharField("Организация", max_length=150)
    inn = models.CharField("ИНН", max_length=12)
    contact_person = models.CharField("Контактное лицо", max_length=100)
    email = models.EmailField("E-mail")
    phone = models.CharField("Телефон", max_length=20, blank=True)
    program = models.ForeignKey(
        "catalog.Program",
        verbose_name="Интересующая программа",
        on_delete=models.PROTECT,
        related_name="requests",
    )
    listeners_file = models.FileField(
        "Список сотрудников (Excel)",
        upload_to="requests/%Y/%m/",
        blank=True,
        help_text="Файл Excel по шаблону: ФИО, дата рождения, должность, e-mail, телефон",
    )
    comment = models.TextField("Комментарий", blank=True)
    created_at = models.DateTimeField("Поступила", auto_now_add=True)
    is_processed = models.BooleanField("Обработана", default=False)

    class Meta:
        db_table = "corporate_requests"
        ordering = ["-created_at"]
        verbose_name = "Заявка корпорации"
        verbose_name_plural = "Заявки корпораций"

    def __str__(self):
        return f"Заявка {self.organization} ({self.program.code})"
