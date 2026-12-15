"""Общие представления: публичные страницы и обработка открытых форм обращений."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, render

from catalog.models import Program

from .forms import CorporateRequestForm, FeedbackForm
from .models import News


def home(request):
    """Главная страница публичного веб-ресурса."""
    programs = Program.objects.filter(status__name="актуальна")[:3]
    news = News.objects.filter(is_published=True)[:3]
    return render(request, "home.html", {"programs": programs, "news": news})


def about(request):
    """Страница «О центре» (п. 1.2 отчёта: Институт дополнительного образования)."""
    return render(request, "core/about.html")


def news_list(request):
    """Новостная лента."""
    news = News.objects.filter(is_published=True).order_by("-published_at")
    return render(request, "core/news_list.html", {"news": news})


def news_detail(request, pk):
    """Публикация целиком."""
    return render(request, "core/news_detail.html",
                  {"item": get_object_or_404(News, pk=pk, is_published=True)})


def faq(request):
    """Вопросы и ответы корпоративных заказчиков."""
    questions = [
        ("Как направить сотрудников на обучение?",
         "Заполните заявку в разделе «Корпоративным заказчикам» или форму заявки: менеджер "
         "университета рассчитает стоимость и подготовит договор."),
        ("Можно ли увидеть, где сейчас находится сотрудник в обучении?",
         "Да. В личном кабинете корпорации доступна отчётная форма Р-С1 «Ход обучения "
         "сотрудников» с текущим этапом каждого слушателя и признаком отставания."),
        ("Как быстро предоставляется отчёт?",
         "Отчётные формы формируются системой из накопленных данных; время выпуска вместо "
         "1–3 рабочих дней — минуты, форма и состав показателей постоянны."),
        ("Кто видит персональные данные сотрудников?",
         "Представитель корпорации видит только сотрудников своей организации и только "
         "сведения, необходимые для отчётности (закон № 152-ФЗ, п. 1.7.3 ТЗ)."),
        ("Где посмотреть выданные документы о квалификации?",
         "В кабинете корпорации — форма Р-С2, в кабинете слушателя — форма Р-Л3, "
         "у менеджера университета — реестр Р-М2."),
    ]
    return render(request, "core/faq.html", {"questions": questions})


def contacts(request):
    """Контакты института и реквизиты для связи."""
    return render(request, "core/contacts.html")


def feedback(request):
    """Форма обратной связи (требование индивидуального задания)."""
    form = FeedbackForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Сообщение отправлено, менеджер университета ответит на указанный e-mail.")
        return render(request, "core/feedback.html", {"form": FeedbackForm()})
    return render(request, "core/feedback.html", {"form": form})


def corporate_request(request):
    """Заявка корпорации на обучение сотрудников (вход отчётного контура)."""
    form = CorporateRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Заявка зарегистрирована. Менеджер свяжется с вами для расчёта стоимости.")
        return render(request, "core/request.html", {"form": CorporateRequestForm()})
    return render(request, "core/request.html", {"form": form})
