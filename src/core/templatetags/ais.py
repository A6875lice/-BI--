# -*- coding: utf-8 -*-
"""Фильтры шаблонов для таблиц кабинетов.

Провайдеры форм (bi/reports.py) возвращают значения своими типами — date, int,
float, None, — чтобы одна и та же выборка давала и таблицу на экране, и .xlsx с
настоящими датами и числами. На экране тип приводит этот фильтр.
"""
from datetime import date, datetime
from decimal import Decimal

from django import template

register = template.Library()


@register.filter(name="display_cell")
def display_cell(value):
    if value is None or value == "":
        return "—"
    if isinstance(value, datetime):
        return value.strftime("%d.%m.%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y")
    if isinstance(value, bool):
        return "да" if value else "нет"
    if isinstance(value, (Decimal, float)):
        return str(int(value)) if value == int(value) else str(value).rstrip("0").rstrip(".")
    return value


@register.filter(name="cell_numeral")
def cell_numeral(value):
    """Выравнивание числовых колонок по правому краю, как в сводных формах."""
    return isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)
