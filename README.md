# АИС «Аналитика ДПО»

Система формирования аналитической отчетности по программам дополнительного образования
корпоративных заказчиков ЧОУ ВО «Московский университет им. С.Ю. Витте».

Автор: Гамова Анастасия Олеговна, 38.03.05 «Бизнес-информатика» (профиль «Цифровая экономика»).
Учебный проект в рамках преддипломной практики (30.11–27.12.2026).

## Стек

Python 3.12, Django 5.2, MySQL 8.0, Bootstrap 5, Chart.js, openpyxl, python-docx.

## Структура репозитория

```
analytics-dpo/
├── README.md            — этот файл
├── requirements.txt     — зависимости Python
├── .env.example         — образец локальных настроек (сам .env в репозиторий не входит)
├── .gitignore
├── docs/                — проектные документы: диаграммы AS IS/TO BE, ER, схема БД, Гант
├── data/                — schema.sql (структура БД), seed.sql (тестовые данные), дампы
└── src/                 — исходный код
    ├── manage.py
    ├── config/          — настройки и корневые URL (settings.py, urls.py)
    ├── accounts/        — пользователи и роли
    ├── catalog/         — публичный ресурс: каталог программ
    ├── contracts/       — заказчики и договоры
    ├── training/        — потоки, слушатели, результаты обучения
    ├── billing/         — счета и оплаты
    ├── bi/              — BI-модуль аналитической отчетности
    ├── core/            — общие страницы, справочники, журнал
    └── templates/       — базовые шаблоны (Bootstrap 5)
```

## Быстрый старт (локально)

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   :: заполнить SECRET_KEY и пароль СУБД
:: создать БД: mysql -u root -p < data\schema.sql
cd src
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Открыть: http://127.0.0.1:8000/
