"""Yuklangan XLSX/CSV faylni xavfsiz o'qish (SEC-08, BUG-05). Faqat `openpyxl` + `csv`.

Tekshiruvlar: kengaytma (.xlsx/.csv), hajm, ZIP ichidagi yoyilgan hajm ("zip bomb"), qatorlar va
ustunlar soni. Natija — oddiy matnli `Table`; Excel `NaN` → `''` (BUG-05), butun son `901234567.0` →
`'901234567'`. Hech qanday formula bajarilmaydi (`data_only=True`).
"""

from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import PurePath
from typing import IO

from apps.core.exceptions import DomainError

XLSX = ".xlsx"
CSV = ".csv"
ALLOWED_EXTENSIONS = (XLSX, CSV)
CSV_DELIMITERS = (",", ";", "\t")
CSV_ENCODINGS = ("utf-8-sig", "cp1251")
MAX_HEADER_LENGTH = 100


class UploadError(DomainError):
    """Fayl o'qib bo'lmaydi yoki cheklovdan oshadi (foydalanuvchiga ko'rsatiladi)."""

    default_message = "Faylni o'qib bo'lmadi."


@dataclass(frozen=True)
class Limits:
    max_bytes: int = 5 * 1024 * 1024
    max_rows: int = 5000
    max_columns: int = 30
    max_unpacked_bytes: int = 50 * 1024 * 1024  # XLSX (ZIP) ichidagi jami hajm

    @classmethod
    def from_settings(cls) -> Limits:
        from django.conf import settings

        return cls(
            max_bytes=getattr(settings, "EXCHANGE_MAX_UPLOAD_BYTES", cls.max_bytes),
            max_rows=getattr(settings, "EXCHANGE_MAX_ROWS", cls.max_rows),
            max_columns=getattr(settings, "EXCHANGE_MAX_COLUMNS", cls.max_columns),
            max_unpacked_bytes=getattr(
                settings, "EXCHANGE_MAX_UNPACKED_BYTES", cls.max_unpacked_bytes
            ),
        )


@dataclass(frozen=True)
class TableRow:
    number: int  # fayldagi qator raqami (1 — sarlavha); xato hisobotida shu ko'rsatiladi
    cells: tuple[str, ...]


@dataclass(frozen=True)
class Table:
    headers: tuple[str, ...]
    rows: tuple[TableRow, ...]
    header_row: int = 1


def cell_to_text(value: object) -> str:
    """Katak qiymati → matn. `None`/NaN → '' (BUG-05)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):  # NaN, ±inf
            return ""
        return str(int(value)) if value.is_integer() else format(Decimal(repr(value)), "f")
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date | time):
        return value.isoformat()
    return str(value).replace("\u00a0", " ").replace("\x00", "").strip()


def read_table(upload: IO[bytes], filename: str, limits: Limits | None = None) -> Table:
    """Faylni `Table` ga aylantiradi; muammo bo'lsa — `UploadError`."""
    limits = limits or Limits.from_settings()
    extension = PurePath(filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise UploadError("Faqat .xlsx yoki .csv fayllar qabul qilinadi.")

    data = upload.read(limits.max_bytes + 1)
    if not data:
        raise UploadError("Fayl bo'sh.")
    if len(data) > limits.max_bytes:
        raise UploadError(f"Fayl juda katta (ko'pi bilan {limits.max_bytes / 1048576:g} MB).")

    raw_rows = _xlsx_rows(data, limits) if extension == XLSX else _csv_rows(data, limits)
    return _build_table(raw_rows, limits)


# --- XLSX ------------------------------------------------------------------------------------
def _xlsx_rows(data: bytes, limits: Limits):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            if "[Content_Types].xml" not in names or not any(
                name.startswith("xl/worksheets/") for name in names
            ):
                raise UploadError("Fayl Excel (.xlsx) formatida emas.")
            if sum(info.file_size for info in archive.infolist()) > limits.max_unpacked_bytes:
                raise UploadError("Fayl ichidagi ma'lumot haddan tashqari katta.")
    except zipfile.BadZipFile:
        raise UploadError("Fayl buzilgan yoki Excel (.xlsx) formatida emas.") from None

    from openpyxl import load_workbook

    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception:  # openpyxl har xil istisno beradi; foydalanuvchiga umumiy xabar yetarli
        raise UploadError("Excel faylini o'qib bo'lmadi: fayl buzilgan.") from None
    try:
        worksheet = workbook.worksheets[0]
        worksheet.reset_dimensions()  # noto'g'ri `dimension` yozuvi qatorlarni yutib yubormasin
        rows = []
        for number, values in enumerate(worksheet.iter_rows(values_only=True), start=1):
            rows.append((number, [cell_to_text(value) for value in values]))
            if len(rows) > limits.max_rows + 50:  # bo'sh qatorlar uchun zaxira
                break
        return rows
    except UploadError:
        raise
    except Exception:
        raise UploadError("Excel faylini o'qib bo'lmadi: fayl buzilgan.") from None
    finally:
        workbook.close()


# --- CSV -------------------------------------------------------------------------------------
def _decode(data: bytes) -> str:
    for encoding in CSV_ENCODINGS:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise UploadError("CSV fayl kodlashi tanilmadi (UTF-8 saqlang).")


def _csv_rows(data: bytes, limits: Limits):
    text = _decode(data)
    first_line = text.split("\n", 1)[0]
    delimiter = max(CSV_DELIMITERS, key=first_line.count)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    rows = []
    try:
        for number, values in enumerate(reader, start=1):
            rows.append((number, [cell_to_text(value) for value in values]))
            if len(rows) > limits.max_rows + 50:
                break
    except csv.Error:
        raise UploadError("CSV faylni o'qib bo'lmadi: format noto'g'ri.") from None
    return rows


# --- Umumiy ----------------------------------------------------------------------------------
def _build_table(raw_rows, limits: Limits) -> Table:
    iterator = iter(raw_rows)
    header_row, headers = 0, None
    for number, cells in iterator:
        if any(cells):
            header_row, headers = number, _trim(cells)
            break
    if headers is None:
        raise UploadError("Faylda sarlavha qatori topilmadi.")
    if len(headers) > limits.max_columns:
        raise UploadError(f"Ustunlar soni {limits.max_columns} tadan oshmasligi kerak.")
    if any(len(header) > MAX_HEADER_LENGTH for header in headers):
        raise UploadError("Sarlavha haddan tashqari uzun — fayl noto'g'ri ko'rinadi.")

    rows: list[TableRow] = []
    width = len(headers)
    for number, cells in iterator:
        if not any(cells):
            continue  # to'liq bo'sh qator
        if len(rows) >= limits.max_rows:
            raise UploadError(f"Qatorlar soni {limits.max_rows} tadan oshmasligi kerak.")
        padded = (cells + [""] * width)[:width]
        rows.append(TableRow(number=number, cells=tuple(padded)))
    if not rows:
        raise UploadError("Faylda ma'lumot qatorlari yo'q (faqat sarlavha).")
    return Table(headers=tuple(headers), rows=tuple(rows), header_row=header_row)


def _trim(cells: list[str]) -> list[str]:
    """Sarlavhaning o'ng tomonidagi bo'sh kataklarni olib tashlaydi."""
    trimmed = list(cells)
    while trimmed and not trimmed[-1]:
        trimmed.pop()
    return trimmed
