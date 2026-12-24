# -*- coding: utf-8 -*-
"""Формирование файлов .docx для выгрузки отчётных форм (ТЗ п. 1.7.4, экспорт документов).

Документ строится из той же выборки, что и экран: служебная шапка (наименование
формы, срез, кто и когда выпустил), одна таблица с жирной строкой заголовков и
подпись источника показателей. Широкие формы (больше семи колонок) кладутся
альбомной ориентацией, чтобы таблица читалась без переносов.

Форматирование намеренно «ручное»: стиль таблицы Table Grid, жирный заголовок,
без повтора шапки на следующей странице и без служебных стилей - документ должен
выглядеть как обычный файл, сохранённый в редакторе.
"""
from datetime import date, datetime
from decimal import Decimal
from urllib.parse import quote

from django.http import HttpResponse

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.shared import Cm, Emu, Pt

from .xlsx import ascii_name

DOCX_CONTENT_TYPE = ("application/vnd.openxmlformats-officedocument"
                     ".wordprocessingml.document")

SIDE_MARGIN = Cm(1.5)
MAX_COL_WIDTH = Cm(7)


def _text(value):
    """Значение ячейки в текст документа (типы приходят из провайдера формы)."""
    if value is None or value == "":
        return "—"
    if isinstance(value, datetime):
        return value.strftime("%d.%m.%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y")
    if isinstance(value, bool):
        return "да" if value else "нет"
    if isinstance(value, (Decimal, float)):
        if value == int(value):
            return str(int(value))
        return str(value).rstrip("0").rstrip(".")
    return str(value)


def _paragraph(doc, text, *, size=9, bold=False, italic=False, space_after=2):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    return p


def build_document(*, title, columns, rows, subtitle="", slice_text="", source="",
                   author="", landscape=None):
    """Возвращает готовый документ python-docx с одной таблицей формы."""
    doc = Document()
    wide = len(columns) > 7 if landscape is None else landscape
    section = doc.sections[0]
    if wide:
        section.orientation = WD_ORIENT.LANDSCAPE
        section.page_width, section.page_height = section.page_height, section.page_width
    for attr in ("left_margin", "right_margin"):
        setattr(section, attr, SIDE_MARGIN)
    section.top_margin = Cm(1.4)
    section.bottom_margin = Cm(1.4)

    _paragraph(doc, title, size=13, bold=True, space_after=4)
    if subtitle:
        _paragraph(doc, subtitle, size=10)
    _paragraph(doc, "Срез: %s" % (slice_text or "все данные"), size=10)
    stamp = "Выпущен: %s" % datetime.now().strftime("%d.%m.%Y %H:%M")
    _paragraph(doc, ("%s; %s" % (author, stamp)) if author else stamp, size=10, space_after=8)

    if not rows:
        _paragraph(doc, "Нет данных по выбранному срезу", size=11, italic=True)
    else:
        size = 8 if len(columns) > 9 else 9
        table = doc.add_table(rows=1 + len(rows), cols=len(columns))
        table.style = "Table Grid"
        table.autofit = False
        # ширины задаются в целых EMU: деление Length даёт float, а setter принимает только int
        usable = int(section.page_width - section.left_margin - section.right_margin)
        per_col = max(usable // max(len(columns), 1), int(Cm(1.4)))
        width = Emu(min(per_col, int(MAX_COL_WIDTH)))
        for i, name in enumerate(columns):
            cell = table.rows[0].cells[i]
            cell.width = width
            table.columns[i].width = width
            cell.text = ""
            run = cell.paragraphs[0].add_run(str(name))
            run.bold = True
            run.font.size = Pt(size)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        for r, row in enumerate(rows, start=1):
            for i in range(len(columns)):
                cell = table.rows[r].cells[i]
                cell.width = width
                cell.text = ""
                run = cell.paragraphs[0].add_run(_text(row[i] if i < len(row) else None))
                run.font.size = Pt(size)

    if source:
        _paragraph(doc, "Источник показателей: %s" % source, size=8, italic=True, space_after=0)
    return doc


def docx_response(*, filename, **kwargs):
    """HttpResponse с готовым .docx в качестве вложения."""
    from io import BytesIO

    doc = build_document(**kwargs)
    props = doc.core_properties
    props.title = kwargs.get("title", "")
    props.subject = kwargs.get("subtitle", "")
    props.author = kwargs.get("author", "")
    props.comments = "Сформирован АИС «Аналитика ДПО»"

    buf = BytesIO()
    doc.save(buf)
    response = HttpResponse(buf.getvalue(), content_type=DOCX_CONTENT_TYPE)
    ascii_fallback = ascii_name(filename).encode("ascii", "ignore").decode() or "report.docx"
    response["Content-Disposition"] = (
        "attachment; filename=\"%s\"; filename*=UTF-8''%s" % (ascii_fallback, quote(filename))
    )
    return response
