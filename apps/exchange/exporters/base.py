"""Eksportning shablon usuli (ARC-02): barcha format uchun bir xil tartib.

`TabularExporter.write()` — qadamlar tartibi o'zgarmaydi: dataset → har bir katakni
formula-injection'dan tozalash (SEC-08) → formatga xos `write_table()`.
Yangi format = `write_table()` ni yozuvchi yangi klass.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from typing import IO

from ..interfaces import Dataset
from ..sanitize import sanitize_cell


class TabularExporter(ABC):
    content_type: str
    extension: str

    def __init__(self, dataset: Dataset):
        self.dataset = dataset

    @property
    def filename(self) -> str:
        return f"{self.dataset.filename_stem}.{self.extension}"

    def write(self, out: IO[bytes]) -> None:  # shablon usul: view farqni bilmaydi (LSP)
        headers = tuple(self.dataset.headers)
        rows = (tuple(sanitize_cell(value) for value in row) for row in self.dataset.rows())
        self.write_table(out, title=self.dataset.title, headers=headers, rows=rows)

    @abstractmethod
    def write_table(
        self,
        out: IO[bytes],
        *,
        title: str,
        headers: Sequence[str],
        rows: Iterable[Sequence[object]],
    ) -> None:
        """Formatga xos yozish. `rows` allaqachon tozalangan."""
