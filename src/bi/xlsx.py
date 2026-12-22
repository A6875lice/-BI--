# -*- coding: utf-8 -*-
"""Формирование файлов .xlsx для выгрузки отчётных форм (ТЗ п. 1.7.4, экспорт документов).

Пишется один лист: служебная шапка (наименование формы, срез, кто и когда выпустил),
затем строка заголовков столбцов и данные. Значения передаются уже типизированными
(число, дата, строка), поэтому в Excel столбцы остаются числами и датами, а не
текстом — выгрузку можно суммировать и фильтровать штатными средствами.
"""
from datetime import date, datetime
from decimal import Decimal
from urllib.parse import quote

from django.http import HttpResponse
from django.utils import timezone

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

NAVY = "1F3864"
HEAD_FILL = "0D6EFD"
ZEBRA = "F2F6FB"
THIN = Side(style="thin", color="BFC9D4")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
MAX_WIDTH = 46


def _sheet_name(name):
    """Имя листа: не более 31 символа, без зарезервированных Excel символов."""
    for char in "[]:*?/\\'":
        name = name.replace(char, "-")
    return (name or "Лист1").strip()[:31] or "Лист1"


def _put(ws, row, column, value, *, font=None, fill=None, number_format=None, align=None, border=None):
    cell = ws.cell(row=row, column=column, value=value)
    if font:
        cell.font = font
    if fill:
        cell.fill = fill
    if number_format:
        cell.number_format = number_format
    if align:
        cell.alignment = align
    if border:
        cell.border = border
    return cell


TRANSLIT = {
    "А": "A", "Б": "B", "В": "V", "Г": "G", "Д": "D", "Е": "E", "Ё": "E", "Ж": "Zh",
    "З": "Z", "И": "I", "Й": "Y", "К": "K", "Л": "L", "М": "M", "Н": "N", "О": "O",
    "П": "P", "Р": "R", "С": "S", "Т": "T", "У": "U", "Ф": "F", "Х": "Kh", "Ц": "Ts",
    "Ч": "Ch", "Ш": "Sh", "Щ": "Sch", "Ъ": "", "Ы": "Y", "Ь": "", "Э": "E", "Ю": "Yu",
    "Я": "Ya",
}


def ascii_name(name):
    """Латинический вариант имени файла: старые браузеры не читают filename*=UTF-8."""
    out = []
    for ch in name:
        up = ch.upper()
        if up in TRANSLIT:
            out.append(TRANSLIT[up] if ch.isupper() else TRANSLIT[up].lower())
        elif ch.isascii():
            out.append(ch)
        else:
            out.append("_")
    return "".join(out)


def _plain(value):
    """Excel не принимает tz-aware datetime (USE_TZ=True) — переводим в локальное naive."""
    if isinstance(value, datetime) and value.tzinfo is not None:
        return timezone.localtime(value).replace(tzinfo=None)
    return value


def _cell_style(value):
    """Формат отображения: дата —ДД.ММ.ГГГГ, дробное — один знак после запятой."""
    if isinstance(value, datetime):
        return "DD.MM.YYYY HH:MM"
    if isinstance(value, date):
        return "DD.MM.YYYY"
    if isinstance(value, (Decimal, float)):
        return "#,##0.00"
    return None


def build_workbook(*, title, columns, rows, subtitle="", slice_text="", source="",
                   author="", sheet=""):
    """Возвращает готовый openpyxl.Workbook с одним листом формы."""
    wb = Workbook()
    ws = wb.active
    ws.title = _sheet_name(sheet or title)
    width = max(len(columns), 1)
    last_col = get_column_letter(width)

    ws.merge_cells(f"A1:{last_col}1")
    _put(ws, 1, 1, title, font=Font(bold=True, size=13, color=NAVY))
    if subtitle:
        ws.merge_cells(f"A2:{last_col}2")
        _put(ws, 2, 1, subtitle, font=Font(size=10, color="4A5568"))
    ws.merge_cells(f"A3:{last_col}3")
    _put(ws, 3, 1, "Срез: %s" % (slice_text or "все данные"), font=Font(size=10, color="4A5568"))
    ws.merge_cells(f"A4:{last_col}4")
    stamp = "Выпущен: %s" % datetime.now().strftime("%d.%m.%Y %H:%M")
    _put(ws, 4, 1, ("%s; %s" % (author, stamp)) if author else stamp,
         font=Font(size=10, color="4A5568"))

    head_row = 6
    for idx, name in enumerate(columns, start=1):
        _put(ws, head_row, idx, name,
             font=Font(bold=True, color="FFFFFF"),
             fill=PatternFill("solid", fgColor=HEAD_FILL),
             align=Alignment(horizontal="center", vertical="center", wrap_text=True))
    ws.row_dimensions[head_row].height = 30

    for offset, row in enumerate(rows):
        r = head_row + 1 + offset
        fill = PatternFill("solid", fgColor=ZEBRA) if offset % 2 else None
        for idx in range(width):
            value = _plain(row[idx]) if idx < len(row) else ""
            _put(ws, r, idx + 1, value, fill=fill, number_format=_cell_style(value),
                 border=BORDER)

    if not rows:
        ws.merge_cells(start_row=head_row + 1, start_column=1, end_row=head_row + 1, end_column=width)
        _put(ws, head_row + 1, 1, "Нет данных по выбранному срезу",
             font=Font(italic=True, color="8A94A6"),
             align=Alignment(horizontal="center"))

    note_row = head_row + max(len(rows), 1) + 2
    if source:
        ws.merge_cells(f"A{note_row}:{last_col}{note_row}")
        _put(ws, note_row, 1, "Источник показателей: %s" % source,
             font=Font(size=9, italic=True, color="8A94A6"))

    for idx, name in enumerate(columns, start=1):
        longest = len(str(name))
        for row in rows[:200]:
            if idx - 1 < len(row) and row[idx - 1] is not None:
                longest = max(longest, len(str(row[idx - 1])))
        ws.column_dimensions[get_column_letter(idx)].width = min(max(longest + 2, 10), MAX_WIDTH)

    if rows:
        ref = "A%d:%s%d" % (head_row, last_col, head_row + len(rows))
        table = Table(displayName="Данные", ref=ref)
        table.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
        ws.add_table(table)
        ws.auto_filter.ref = ref
    ws.freeze_panes = "A%d" % (head_row + 1)
    return wb


def xlsx_response(*, filename, **kwargs):
    """HttpResponse с готовым .xlsx и вложением для скачивания браузером."""
    from io import BytesIO

    wb = build_workbook(**kwargs)
    buf = BytesIO()
    wb.save(buf)
    response = HttpResponse(buf.getvalue(), content_type=XLSX_CONTENT_TYPE)
    ascii_fallback = ascii_name(filename).encode("ascii", "ignore").decode() or "report.xlsx"
    response["Content-Disposition"] = (
        "attachment; filename=\"%s\"; filename*=UTF-8''%s" % (ascii_fallback, quote(filename))
    )
    response["X-Accel-Buffering"] = "no"
    return response
