"""Модели подсистемы обучения: партии импорта списков слушателей."""
from django.db import models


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
