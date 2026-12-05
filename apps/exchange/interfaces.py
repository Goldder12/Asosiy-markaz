"""Tor interfeyslar (ISP, DIP, LSP). View'lar faqat shularni biladi: ORM, openpyxl, csv emas.

- `Dataset`   — eksport uchun jadval (sarlavha + qatorlar); formatni bilmaydi.
- `Exporter`  — datasetni baytlarga yozadi (XLSX, CSV, ...): bir-birining o'rniga ishlatiladi.
- `Importer`  — o'qilgan jadvalni tekshiradi va (dry-run bo'lmasa) bazaga yozadi.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import IO, TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from .importers.base import ImportReport
    from .reading import Table


class Dataset(Protocol):
    title: str  # varaq nomi
    headers: Sequence[str]

    @property
    def filename_stem(self) -> str: ...

    def rows(self) -> Iterable[Sequence[object]]: ...


class Exporter(Protocol):
    content_type: str
    filename: str

    def write(self, out: IO[bytes]) -> None: ...


class Importer(Protocol):
    def run(self, table: Table, *, dry_run: bool) -> ImportReport: ...
