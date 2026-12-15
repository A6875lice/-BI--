"""Представления публичного каталога программ и раздела для корпоративных заказчиков."""
from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .models import Module, Program


def program_list(request):
    """Каталог программ: фильтр по категории, поиск по названию и шифру."""
    programs = Program.objects.select_related("status")
    categories = sorted(set(Program.objects.values_list("category", flat=True)))
    category = request.GET.get("category", "")
    query = request.GET.get("q", "")
    if category:
        programs = programs.filter(category=category)
    if query:
        programs = programs.filter(Q(title__icontains=query) | Q(code__icontains=query))
    return render(request, "catalog/program_list.html", {
        "programs": programs,
        "categories": categories,
        "category": category,
        "query": query,
    })


def program_detail(request, pk):
    """Страница программы: аннотация, часы, тариф, состав модулей."""
    program = get_object_or_404(Program.objects.select_related("status"), pk=pk)
    return render(request, "catalog/program_detail.html", {
        "program": program,
        "modules": Module.objects.filter(program=program),
    })


def corporate(request):
    """Раздел «Корпоративным заказчикам»: порядок подключения и состав отчётности."""
    steps = [
        ("Заявка на обучение", "Организация направляет заявку с перечнем сотрудников и программой "
                               "обучения (форма заявки на сайте или письмо)."),
        ("Расчёт и договор", "Менеджер университета рассчитывает стоимость и регистрирует договор "
                             "как справочный разрез отчётности: номер, сроки, программа, "
                             "плановая численность, сумма."),
        ("Обучение", "Слушатели проходят модули на действующей образовательной платформе "
                     "Университета; результаты вносит преподаватель (тьютор)."),
        ("Отчётность", "Ход обучения, результаты аттестации и выданные документы доступны в личном "
                       "кабинете организации без запроса менеджеру — формы Р-С1, Р-С2, Р-С3."),
    ]
    return render(request, "catalog/corporate.html", {"steps": steps})
