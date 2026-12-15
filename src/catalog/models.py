"""Модели каталога: программы ДПО и их учебные модули (п. 2.5.2)."""
from django.db import models
from core.models import Status


class Program(models.Model):
    """Программа дополнительного профессионального образования (programs)."""

    code = models.CharField("Шифр", max_length=20, unique=True)
    title = models.CharField("Название", max_length=200)
    category = models.CharField("Категория", max_length=100)
    hours = models.PositiveIntegerField("Количество часов")
    description = models.TextField("Аннотация", blank=True)
    tariff = models.DecimalField("Тариф за слушателя", max_digits=10, decimal_places=2)
    status = models.ForeignKey(
        Status,
        verbose_name="Статус",
        on_delete=models.PROTECT,
        limit_choices_to={"entity_type": "program"},
        related_name="programs",
    )

    class Meta:
        db_table = "programs"
        ordering = ["title"]
        verbose_name = "Программа ДПО"
        verbose_name_plural = "Программы ДПО"

    def __str__(self):
        return f"{self.code} {self.title}"

    @property
    def is_actual(self):
        return self.status.name == "актуальна"


class Module(models.Model):
    """Учебный модуль программы (modules)."""

    program = models.ForeignKey(
        Program, verbose_name="Программа", on_delete=models.CASCADE, related_name="modules"
    )
    seq_num = models.PositiveSmallIntegerField("Порядковый номер")
    title = models.CharField("Название", max_length=200)
    hours = models.PositiveIntegerField("Часы")
    description = models.TextField("Описание", blank=True)

    class Meta:
        db_table = "modules"
        ordering = ["program__code", "seq_num"]
        constraints = [
            models.UniqueConstraint(fields=["program", "seq_num"], name="uq_module_seq"),
        ]
        verbose_name = "Модуль программы"
        verbose_name_plural = "Модули программ"

    def __str__(self):
        return f"{self.program.code}/{self.seq_num} {self.title}"
