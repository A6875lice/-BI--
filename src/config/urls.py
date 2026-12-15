"""Главная URL-конфигурация АИС «Аналитика ДПО»."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),          # встроенная панель Django
    path("", include("core.urls")),           # публичная часть и экраны app=core
    path("", include("catalog.urls")),        # каталог программ, раздел для заказчиков
    path("", include("accounts.urls")),       # вход, регистрация, пользователи
    path("", include("contracts.urls")),      # заказчики и договоры как разрез отчётности
    path("", include("training.urls")),       # потоки, контингент, ввод результатов
    path("", include("bi.urls")),             # отчётные формы и журналы
]

if settings.DEBUG:
    # раздача статики (тема css/style.css) и загруженных файлов в разработке
    urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
