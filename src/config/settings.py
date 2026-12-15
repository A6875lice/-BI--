"""
Настройки проекта АИС «Аналитика ДПО».
ЧОУ ВО «Московский университет им. С.Ю. Витте», преддипломная практика,
Гамова Анастасия Олеговна, 38.03.05 «Бизнес-информатика».

Конфиденциальные значения (секретный ключ, доступ к СУБД) читаются из файла
.env в корне репозитория; в репозиторий попадает только .env.example.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# src/config/settings.py -> BASE_DIR = src/
BASE_DIR = Path(__file__).resolve().parent.parent

# Файл с локальными секретами лежит в корне репозитория (на уровень выше src/)
load_dotenv(BASE_DIR.parent / ".env")

# SECURITY WARNING: держите секретный ключ только в .env, не в репозитории
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-insecure-key-change-me")
DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [
    h.strip() for h in os.getenv("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()
]

# ---------------------------------------------------------------- приложения
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

# Подсистемы АИС «Аналитика ДПО» (соответствуют ТЗ, п. 1.7.4)
PROJECT_APPS = [
    "core",        # общие функции: главная страница, справочники, журнал
    "accounts",    # пользователи и роли
    "catalog",     # публичный веб-ресурс: каталог программ
    "contracts",   # заказчики и договоры (справочный разрез отчётности)
    "training",    # потоки, контингент, прогресс по этапам, результаты,
                   # выдаваемые документы, нагрузка преподавателей
    "bi",          # BI-модуль аналитической отчетности
]

INSTALLED_APPS = DJANGO_APPS + PROJECT_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.user_context",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ------------------------------------------------------------------ БД
# Целевая СУБД проекта — MySQL 8.0 (требование задания; на PythonAnywhere MySQL).
# Для локального старта каркаса без установленного MySQL можно временно
# указать в .env строку DB_ENGINE=sqlite — тогда используется файл SQLite.
# Скрипт создания целевой структуры БД — data/schema.sql (п. 2.5.4 отчета).
DB_ENGINE = os.getenv("DB_ENGINE", "mysql")

if DB_ENGINE == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.getenv("DB_NAME", "analytics_dpo"),
            "USER": os.getenv("DB_USER", "root"),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "127.0.0.1"),
            "PORT": os.getenv("DB_PORT", "3306"),
            "OPTIONS": {
                "charset": "utf8mb4",
            },
        }
    }

# ---------------------------------------------------------------- аутентификация
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"

# ---------------------------------------------------------------- локализация
LANGUAGE_CODE = "ru-ru"
TIME_ZONE = "Europe/Moscow"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------- статика/файлы
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

# Загружаемые файлы (сканы договоров, файлы отчетов) — доступ к файловой системе
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
