# -*- coding: utf-8 -*-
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
    return isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)
