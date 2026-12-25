from django.apps import apps
from django.contrib.auth.models import Group, User
from django.core.validators import (
    MaxValueValidator,
    MinValueValidator,
    RegexValidator,
    validate_email,
)
from django.forms import (
    CharField,
    CheckboxInput,
    ChoiceField,
    EmailField,
    Form,
    PasswordInput,
    modelform_factory,
)
from django.forms.widgets import DateInput

from accounts.models import UserProfile, teacher_of
from catalog.models import Module
from core.registry import ROLE_GROUPS, ROLE_TITLES
from training.models import Enrollment


from decimal import Decimal

GRADE_RULES = {"grade": [MinValueValidator(2, "Балл ниже 2 не допускается"),
                         MaxValueValidator(5, "Балл выше 5 не допускается")],
               "attendance": [MinValueValidator(Decimal("0"),
                                                "Посещаемость не может быть отрицательной"),
                              MaxValueValidator(Decimal("100"),
                                                "Посещаемость указывается в процентах от 0 до 100")]}


class UserRecordForm(Form):
    username = CharField(label="Логин (рабочий e-mail)", max_length=150)
    first_name = CharField(label="ФИО", max_length=150, required=False)
    email = EmailField(label="E-mail для уведомлений", required=False)
    password = CharField(label="Пароль", min_length=8, widget=PasswordInput)
    role = ChoiceField(label="Роль", choices=[(k, v) for k, v in ROLE_TITLES.items()])
    client = CharField(label="Организация (ИНН или часть названия)", required=False, max_length=150)

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise ValueError("Учётная запись с таким логином уже создана")
        if self.cleaned_data.get("email"):
            validate_email(self.cleaned_data["email"])
        return username

    def clean_password(self):
        password = self.cleaned_data["password"]
        if password.isdigit() or password.isalpha():
            raise ValueError("Пароль должен содержать буквы и цифры")
        return password

    def save(self):
        from contracts.models import CorporateClient

        user = User.objects.create_user(
            username=self.cleaned_data["username"],
            password=self.cleaned_data["password"],
            email=self.cleaned_data.get("email") or "",
            first_name=self.cleaned_data.get("first_name") or "",
        )
        role = self.cleaned_data["role"]
        group, _ = Group.objects.get_or_create(name=ROLE_GROUPS[role])
        user.groups.add(group)
        client_value = (self.cleaned_data.get("client") or "").strip()
        if role == "client" and client_value:
            client = (CorporateClient.objects.filter(inn=client_value).first()
                      or CorporateClient.objects.filter(name__icontains=client_value).first())
            if client is not None:
                UserProfile.objects.create(user=user, client=client)
        return user


def _teacher_enrollments(request):
    teacher = teacher_of(request.user)
    qs = Enrollment.objects.select_related("cohort", "listener").order_by(
        "cohort__name", "listener__full_name")
    return qs.filter(cohort__teacher_id=teacher.id) if teacher else qs.none()


def _teacher_modules(request):
    teacher = teacher_of(request.user)
    qs = Module.objects.order_by("program__code", "seq_num")
    return qs.filter(program__cohorts__teacher_id=teacher.id).distinct() if teacher else qs.none()


CREATE = {
    "manager_clients": {
        "model": "contracts.CorporateClient",
        "fields": ["name", "inn", "kpp", "industry", "legal_address", "contact_person",
                   "contact_email", "contact_phone", "reg_date"],
        "labels": {"name": "Наименование", "inn": "ИНН (10 цифр)", "kpp": "КПП",
                   "industry": "Отрасль", "legal_address": "Юридический адрес",
                   "contact_person": "Контактное лицо", "contact_email": "E-mail",
                   "contact_phone": "Телефон", "reg_date": "Дата регистрации в системе"},
        "validators": {"inn": [RegexValidator(r"^\d{10}$", "ИНН заказчика — 10 цифр")]},
    },
    "manager_contracts": {
        "model": "contracts.Contract",
        "fields": ["contract_number", "client", "sign_date", "start_date", "end_date",
                   "total_amount", "planned_listeners", "status", "notes"],
        "labels": {"contract_number": "Номер", "client": "Заказчик", "sign_date": "Дата подписания",
                   "start_date": "Начало", "end_date": "Окончание", "total_amount": "Сумма, руб.",
                   "planned_listeners": "План слушателей", "status": "Статус",
                   "notes": "Примечание"},
        "validators": {"total_amount": [MinValueValidator(Decimal("0"),
                                                          "Сумма не может быть отрицательной")]},
        "date_order": [("sign_date", "start_date", "Договор подписан позже начала обучения"),
                       ("start_date", "end_date", "Дата окончания раньше даты начала")],
    },
    "manager_cohorts": {
        "model": "training.Cohort",
        "fields": ["name", "program", "contract", "teacher", "start_date", "end_date",
                   "planned_listeners", "status"],
        "labels": {"name": "Наименование потока", "program": "Программа", "contract": "Договор",
                   "teacher": "Преподаватель", "start_date": "Начало", "end_date": "Окончание",
                   "planned_listeners": "План", "status": "Статус"},
        "date_order": [("start_date", "end_date", "Дата окончания раньше даты начала")],
    },
    "manager_assignments": {
        "model": "training.TeachingAssignment",
        "fields": ["teacher", "cohort", "module", "planned_hours", "fact_hours", "period"],
        "labels": {"teacher": "Преподаватель", "cohort": "Поток", "module": "Модуль",
                   "planned_hours": "Часы план", "fact_hours": "Часы факт", "period": "Период (ГГГГ-ММ)"},
        "validators": {"planned_hours": [MinValueValidator(0, "Плановые часы не могут быть отрицательными")],
                       "fact_hours": [MinValueValidator(0, "Фактические часы не могут быть отрицательными")]},
    },
    "teacher_results": {
        "model": "training.LearningResult",
        "fields": ["enrollment", "module", "attempt", "grade", "attendance",
                   "completion_date", "status", "comment"],
        "labels": {"enrollment": "Слушатель потока", "module": "Модуль", "attempt": "Попытка",
                   "grade": "Балл", "attendance": "Посещаемость, %",
                   "completion_date": "Дата закрытия", "status": "Зачтено / не зачтено",
                   "comment": "Комментарий"},
        "querysets": {"enrollment": _teacher_enrollments, "module": _teacher_modules},
        "validators": GRADE_RULES,
    },
    "teacher_exam": {
        "model": "training.LearningResult",
        "fields": ["enrollment", "module", "attempt", "grade", "completion_date",
                   "status", "comment"],
        "labels": {"enrollment": "Слушатель потока", "module": "Модуль аттестации",
                   "attempt": "Попытка", "grade": "Балл", "completion_date": "Дата сдачи",
                   "status": "Зачтено / не зачтено", "comment": "Комментарий"},
        "querysets": {"enrollment": _teacher_enrollments, "module": _teacher_modules},
        "validators": GRADE_RULES,
    },
    "admin_users": {"form": UserRecordForm},
    "admin_reference": {
        "model": "core.Status",
        "fields": ["entity_type", "name"],
        "labels": {"entity_type": "Тип объекта", "name": "Наименование статуса"},
    },
    "admin_forms": {
        "model": "bi.ReportForm",
        "fields": ["form_code", "title", "role_code", "periodicity", "formats", "is_active"],
        "labels": {"form_code": "Код", "title": "Наименование", "role_code": "Роль-потребитель",
                   "periodicity": "Периодичность", "formats": "Форматы", "is_active": "Активна"},
    },
    "admin_news": {
        "model": "core.News",
        "fields": ["title", "short_description", "body", "published_at", "is_published"],
        "labels": {"title": "Заголовок", "short_description": "Краткое описание",
                   "body": "Текст новости", "published_at": "Дата публикации",
                   "is_published": "Опубликована"},
    },
}


def _date_widgets(model, names):
    out = {}
    for name in names:
        field = model._meta.get_field(name)
        if getattr(field, "get_internal_type", lambda: "")() == "DateField":
            out[name] = DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    return out


def _with_date_order(factory, pairs):
    class OrderedForm(factory):
        def clean(self):
            data = super().clean()
            for first, second, message in pairs:
                start, end = data.get(first), data.get(second)
                if start and end and start > end:
                    self.add_error(second, message)
            return data

    return OrderedForm


def can_create(key):
    return key in CREATE


def build_form(key, request, data=None):
    cfg = CREATE[key]
    if "form" in cfg:
        form = cfg["form"](data) if data else cfg["form"]()
    else:
        model = apps.get_model(cfg["model"])
        factory = modelform_factory(
            model,
            fields=cfg["fields"],
            labels=cfg.get("labels", {}),
            widgets=_date_widgets(model, cfg["fields"]),
        )
        if cfg.get("date_order"):
            factory = _with_date_order(factory, cfg["date_order"])
        form = factory(data) if data else factory()
        for name, callback in cfg.get("querysets", {}).items():
            if name in form.fields:
                form.fields[name].queryset = callback(request)
        for name, validators in cfg.get("validators", {}).items():
            if name in form.fields:
                form.fields[name].validators = list(form.fields[name].validators) + list(validators)
    for field in form.fields.values():
        widget = field.widget
        widget.attrs.setdefault("class",
                                "form-check-input" if isinstance(widget, CheckboxInput)
                                else "form-control")
    return form
