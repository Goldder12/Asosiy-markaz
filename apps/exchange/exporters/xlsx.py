"""XLSX eksport (BUG-12: to'g'ri content-type). Faqat `openpyxl`, `pandas` yo'q."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import IO

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font

from ..registry import register_format
from .base import TabularExporter

XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_BAD_SHEET_CHARS = re.compile(r"[\[\]:*?/\\]")
MAX_COLUMN_WIDTH = 50


def sheet_title(title: str) -> str:
    """Excel varaq nomi: ≤ 31 belgi, `[]:*?/\\` yo'q."""
    cleaned = _BAD_SHEET_CHARS.sub(" ", title).strip()
    return (cleaned or "Varaq")[:31]


@register_format("xlsx")
class XlsxExporter(TabularExporter):
    content_type = XLSX_CONTENT_TYPE
    extension = "xlsx"
    label = "Excel (.xlsx)"

    def write_table(
        self,
        out: IO[bytes],
        *,
        title: str,
        headers: Sequence[str],
        rows: Iterable[Sequence[object]],
    ) -> None:
        workbook = Workbook(write_only=True)
        sheet = workbook.create_sheet(sheet_title(title))
        sheet.freeze_panes = "A2"

        widths = [len(str(header)) for header in headers]
        bold = Font(bold=True)
        header_cells = []
        for header in headers:
            cell = WriteOnlyCell(sheet, value=header)
            cell.font = bold
            header_cells.append(cell)

        body = []
        for row in rows:
            body.append(row)
            for index, value in enumerate(row[: len(widths)]):
                widths[index] = max(widths[index], len(str(value)) if value is not None else 0)

        for index, width in enumerate(widths, start=1):
            letter = chr(ord("A") + index - 1) if index <= 26 else None
            if letter:  # 26 ustundan oshmaydigan jadvallar; kengligi — qulaylik uchun
                sheet.column_dimensions[letter].width = min(width + 2, MAX_COLUMN_WIDTH)

        sheet.append(header_cells)
        for row in body:
            sheet.append(list(row))
        workbook.save(out)
