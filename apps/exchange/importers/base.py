"""Importning umumiy tartibi (shablon usul): tekshirish → rejalashtirish → yozish (dry-run emas).

Kafolatlar:
- **yarim holda qolmaydi**: bitta xato qator bo'lsa HECH NARSA yozilmaydi; yozish — bitta
  tranzaksiyada;
- **dry-run** (oldindan ko'rish): xuddi shu tekshiruv, lekin yozmaydi;
- xatolar qator raqami va sababi bilan (`RowError`) qaytadi — `print` bilan yutilmaydi (BUG-04);
- balans/maosh importdan o'zgarmaydi (BIZ-03): bunday ustunlar e'tiborga olinmaydi,
  ogohlantiriladi.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ..columns import Column, normalize_header
from .fields import RowValues

if TYPE_CHECKING:
    from ..reading import Table

FINANCIAL_HEADERS = {"maosh", "balans", "oyliktulov", "oyliktolov"}
MAX_REPORTED_ERRORS = 200


@dataclass(frozen=True)
class RowError:
    row: int  # fayldagi qator raqami (0 — butun fayl/sarlavha)
    message: str


@dataclass
class ParsedRow:
    row: int
    data: dict


@dataclass
class Plan:
    creates: list = field(default_factory=list)
    updates: list = field(default_factory=list)
    update_fields: list[str] = field(default_factory=list)
    unchanged: int = 0


@dataclass
class ImportReport:
    importer: str
    dry_run: bool
    total: int = 0
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    errors: list[RowError] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    committed: bool = False

    @property
    def ok(self) -> bool:
        return not self.errors

    @property
    def hidden_errors(self) -> int:
        return max(len(self.errors) - MAX_REPORTED_ERRORS, 0)

    @property
    def shown_errors(self) -> list[RowError]:
        return self.errors[:MAX_REPORTED_ERRORS]

    def add_error(self, row: int, message: str) -> None:
        self.errors.append(RowError(row, message))


class BaseImporter(ABC):
    name: str
    title: str
    columns: tuple[Column, ...]
    readonly_columns: tuple[Column, ...] = ()  # eksportda bor, importda jimgina o'tkazib yuboriladi
    allowed_roles: tuple[str, ...]
    template_filename: str
    success_url_name: str

    def __init__(self, repository=None):
        self.repository = repository or self.default_repository()

    # -- o'rnatish nuqtalari -----------------------------------------------------------------
    @staticmethod
    @abstractmethod
    def default_repository(): ...

    @abstractmethod
    def parse_row(self, values: RowValues) -> dict:
        """Qatorni tekshiradi (xatolar `values.errors` ga) va toza `dict` qaytaradi."""

    @abstractmethod
    def row_key(self, data: dict) -> tuple:
        """Fayl ichida takrorni aniqlash uchun kalit."""

    @abstractmethod
    def plan(self, rows: list[ParsedRow], report: ImportReport) -> Plan:
        """Bazadagi ma'lumot bilan solishtiradi: nimani yaratish/yangilash (xatolar `report` ga)."""

    # -- asosiy oqim -------------------------------------------------------------------------
    def run(self, table: Table, *, dry_run: bool) -> ImportReport:
        report = ImportReport(importer=self.name, dry_run=dry_run, total=len(table.rows))
        index = self._map_headers(table, report)
        if index is None:
            return report

        parsed = self._parse_rows(table, index, report)
        self._check_duplicates(parsed, report)
        if report.errors:
            return report

        with self.repository.atomic():
            plan = self.plan(parsed, report)
            if report.errors:
                return report
            report.created, report.updated = len(plan.creates), len(plan.updates)
            report.unchanged = plan.unchanged
            if not dry_run:
                self.apply(plan)  # `ImportConflict` ko'tarilsa tranzaksiya qaytariladi
                report.committed = True
        return report

    def apply(self, plan: Plan) -> None:
        self.repository.bulk_create(plan.creates)  # PERF-03
        self.repository.bulk_update(plan.updates, plan.update_fields)

    # -- ichki -------------------------------------------------------------------------------
    def _map_headers(self, table: Table, report: ImportReport) -> dict[str, int] | None:
        known = {name: column for column in self.columns for name in column.names}
        readonly = {column.normalized for column in self.readonly_columns}
        index: dict[str, int] = {}
        for position, header in enumerate(table.headers):
            normalized = normalize_header(header)
            column = known.get(normalized)
            if column is None:
                if normalized and normalized not in readonly:
                    report.warnings.append(self._ignored_message(header, normalized))
                continue
            if column.key in index:
                report.add_error(
                    table.header_row, f"«{column.header}» ustuni fayl sarlavhasida takrorlangan."
                )
                continue
            index[column.key] = position
        for column in self.columns:
            if column.required and column.key not in index:
                report.add_error(
                    table.header_row,
                    f"Majburiy «{column.header}» ustuni topilmadi. "
                    f"Kutilgan ustunlar: {', '.join(c.header for c in self.columns)}.",
                )
        return None if report.errors else index

    @staticmethod
    def _ignored_message(header: str, normalized: str) -> str:
        if normalized in FINANCIAL_HEADERS:
            return (
                f"«{header}» ustuni e'tiborga olinmadi: maosh va balans import orqali "
                "o'zgartirilmaydi."
            )
        return f"«{header}» ustuni tanilmadi va e'tiborga olinmadi."

    def _parse_rows(self, table: Table, index: dict[str, int], report: ImportReport):
        labels = {column.key: column.header for column in self.columns}
        parsed: list[ParsedRow] = []
        for row in table.rows:
            raw = {key: row.cells[position] for key, position in index.items()}
            values = RowValues(raw, labels)
            data = self.parse_row(values)
            if values.errors:
                for message in values.errors:
                    report.add_error(row.number, message)
                continue
            parsed.append(ParsedRow(row.number, data))
        return parsed

    def _check_duplicates(self, parsed: list[ParsedRow], report: ImportReport) -> None:
        seen: dict[tuple, int] = {}
        for item in parsed:
            key = self.row_key(item.data)
            if key in seen:
                report.add_error(
                    item.row, f"Bu qator {seen[key]}-qator bilan takrorlangan (bir xil kalit)."
                )
            else:
                seen[key] = item.row
