"""Import shablonlarini (.xlsx) importer ustunlaridan yasaydi — shablon va importer hech qachon
ajralib ketmaydi. Django'ga bog'liq emas. `python manage.py build_import_templates` ishlatadi."""

from __future__ import annotations

import io
from collections.abc import Sequence

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from .columns import Column

REQUIRED_FILL = PatternFill("solid", fgColor="FFF2CC")


def build_template(columns: Sequence[Column], title: str = "Shablon") -> bytes:
    """Sarlavha qatori (majburiylari ajratilgan) + bitta namuna qator."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = title[:31]
    sheet.append([column.header for column in columns])
    sheet.append([column.example for column in columns])
    for index, column in enumerate(columns, start=1):
        cell = sheet.cell(row=1, column=index)
        cell.font = Font(bold=True)
        if column.required:
            cell.fill = REQUIRED_FILL
        letter = chr(ord("A") + index - 1)
        sheet.column_dimensions[letter].width = max(len(column.header), len(column.example)) + 4
    sheet.freeze_panes = "A2"
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
