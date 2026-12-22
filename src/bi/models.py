"""Модели BI-модуля: справочник отчётных форм и журнал их выпусков."""
from django.db import models


class ReportForm(models.Model):
    """Справочник отчётных форм (таблица report_forms, п. 2.5.4).

    Меню личных кабинетов, права доступа и журнал выпусков строятся по этому
    справочнику, поэтому перечень форм не «зашит» в шаблоны и представления.
    """

    ROLE_CHOICES = [
        ("manager", "Менеджер университета"),
        ("client", "Представитель корпорации-заказчика"),
        ("listener", "Слушатель"),
    ]

    form_code = models.CharField("Код формы", max_length=10, unique=True)
    title = models.CharField("Наименование", max_length=200)
    role_code = models.CharField("Роль-потребитель", max_length=30, choices=ROLE_CHOICES)
    periodicity = models.CharField("Периодичность", max_length=50)
    formats = models.CharField("Форматы выгрузки", max_length=20, default="xlsx")
    is_active = models.BooleanField("Активна", default=True)

    class Meta:
        db_table = "report_forms"
        ordering = ["form_code"]
        verbose_name = "Отчётная форма"
        verbose_name_plural = "Отчётные формы"

    def __str__(self):
        return f"{self.form_code} {self.title}"


class ReportLog(models.Model):
    """Журнал сформированных отчётов (таблица report_log, п. 2.5.4)."""

    user = models.ForeignKey(
        "auth.User", verbose_name="Пользователь", on_delete=models.PROTECT,
        related_name="report_logs",
    )
    form = models.ForeignKey(
        ReportForm, verbose_name="Форма", on_delete=models.PROTECT,
        related_name="logs", null=True, blank=True,
    )
    report_type = models.CharField("Код выпуска", max_length=50)
    file_format = models.CharField("Формат файла", max_length=10, default="xlsx")
    params = models.CharField("Параметры среза", max_length=500, blank=True)
    created_at = models.DateTimeField("Выпущен", auto_now_add=True)

    class Meta:
        db_table = "report_log"
        ordering = ["-created_at"]
        verbose_name = "Запись журнала отчётов"
        verbose_name_plural = "Журнал сформированных отчётов"

    def __str__(self):
        return f"{self.report_type} — {self.created_at:%d.%m.%Y %H:%M}"
