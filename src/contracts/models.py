from django.db import models

from core.models import Status


class CorporateClient(models.Model):

    name = models.CharField("Наименование", max_length=150)
    inn = models.CharField("ИНН", max_length=10, unique=True)
    kpp = models.CharField("КПП", max_length=9, blank=True)
    industry = models.CharField("Отрасль", max_length=100)
    legal_address = models.CharField("Юридический адрес", max_length=200)
    contact_person = models.CharField("Контактное лицо", max_length=100)
    contact_email = models.EmailField("E-mail контакта")
    contact_phone = models.CharField("Телефон", max_length=20, blank=True)
    reg_date = models.DateField("Дата регистрации в системе")

    class Meta:
        db_table = "corporate_clients"
        ordering = ["name"]
        verbose_name = "Корпоративный заказчик"
        verbose_name_plural = "Корпоративные заказчики"

    def __str__(self):
        return self.name


class Contract(models.Model):

    contract_number = models.CharField("Номер", max_length=30, unique=True)
    client = models.ForeignKey(
        CorporateClient, verbose_name="Заказчик", on_delete=models.PROTECT, related_name="contracts"
    )
    sign_date = models.DateField("Дата подписания")
    start_date = models.DateField("Начало")
    end_date = models.DateField("Окончание")
    total_amount = models.DecimalField("Сумма", max_digits=12, decimal_places=2)
    planned_listeners = models.PositiveIntegerField("План слушателей")
    status = models.ForeignKey(
        Status,
        verbose_name="Статус",
        on_delete=models.PROTECT,
        limit_choices_to={"entity_type": "contract"},
        related_name="contracts",
    )
    contract_file = models.CharField("Файл договора", max_length=255, blank=True)
    notes = models.CharField("Примечание", max_length=500, blank=True)

    class Meta:
        db_table = "contracts"
        ordering = ["-sign_date"]
        verbose_name = "Договор"
        verbose_name_plural = "Договоры"

    def __str__(self):
        return self.contract_number
