"""CSV eksport: UTF-8 + BOM (Excel o'zbekcha harflarni to'g'ri ochishi uchun)."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Sequence
from typing import IO

from ..registry import register_format
from .base import TabularExporter


@register_format("csv")
class CsvExporter(TabularExporter):
    content_type = "text/csv; charset=utf-8"
    extension = "csv"
    label = "CSV (.csv)"

    def write_table(
        self,
        out: IO[bytes],
        *,
        title: str,
        headers: Sequence[str],
        rows: Iterable[Sequence[object]],
    ) -> None:
        text = io.TextIOWrapper(out, encoding="utf-8-sig", newline="")
        writer = csv.writer(text)
        writer.writerow(headers)
        for row in rows:
            writer.writerow(["" if value is None else value for value in row])
        text.flush()
        text.detach()  # `out` yopilib ketmasin
