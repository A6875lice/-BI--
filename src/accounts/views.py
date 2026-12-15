"""Представления входа и регистрации; роль пользователя определяется группой Django."""
from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import Group, User
from django.core.validators import validate_integer
from django.forms import CharField, Form, PasswordInput, ValidationError
from django.shortcuts import redirect, render

from core.registry import CABINET_ENTRY, ROLE_GROUPS, user_role


class RegisterForm(Form):
    """Регистрация представителя корпорации-заказчика (публичная форма)."""

    full_name = CharField(label="ФИО", max_length=150)
    email = CharField(label="Рабочий e-mail", max_length=100)
    organization = CharField(label="Организация", max_length=150)
    inn = CharField(label="ИНН организации", max_length=12, required=False)
    password = CharField(label="Пароль", widget=PasswordInput)

    def clean_inn(self):
        inn = self.cleaned_data["inn"]
        if inn:
            try:
                validate_integer(inn)
            except ValidationError:
                raise ValidationError("ИНН указывается цифрами.")
            if len(inn) != 10:
                raise ValidationError("ИНН юридического лица состоит из 10 цифр.")
        return inn


def login_view(request):
    """Вход в систему: проверка учётных данных и переход в кабинет роли."""
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            candidate = form.get_user()
            user = authenticate(request, username=candidate.username,
                                password=form.cleaned_data["password"])
            if user is None:
                messages.error(request, "Учётная запись заблокирована или недоступна.")
            else:
                login(request, user)
                messages.success(request, "Вход выполнен: %s" % user.get_username())
                return redirect(request.GET.get("next") or CABINET_ENTRY[user_role(user)])
    else:
        form = AuthenticationForm()
    for bound in form:
        bound.field.widget.attrs.setdefault("class", "form-control")
    return render(request, "accounts/login.html", {"form": form})


def register_view(request):
    """Регистрация представителя корпорации; учётная запись получает роль заказчика."""
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if User.objects.filter(username=form.cleaned_data["email"]).exists():
            form.add_error("email", "Учётная запись с таким e-mail уже зарегистрирована.")
        else:
            user = User.objects.create_user(
                username=form.cleaned_data["email"],
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password"],
                first_name=form.cleaned_data["full_name"],
            )
            group, _ = Group.objects.get_or_create(name=ROLE_GROUPS["client"])
            user.groups.add(group)
            messages.success(request, "Учётная запись создана. Привязку к организации выполнит "
                                      "менеджер университета.")
            return redirect("login")
    for bound in form:
        bound.field.widget.attrs.setdefault("class", "form-control")
    return render(request, "accounts/register.html", {"form": form})
