"""Qarzdorlik hisoboti: faol yozilish × oy − amaldagi to'lovlar (chegirma hisobga olinadi)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from apps.core.periods import Period

from ..repositories import QarzRepository

ZERO = Decimal(0)


@dataclass(frozen=True)
class QarzRow:
    yozilish: object
    kutilgan: Decimal  # guruh narxi − chegirma
    tolangan: Decimal

    @property
    def qarz(self) -> Decimal:
        return max(self.kutilgan - self.tolangan, ZERO)


@dataclass(frozen=True)
class QarzReport:
    davr: Period
    rows: list[QarzRow] = field(default_factory=list)

    @property
    def kutilgan(self) -> Decimal:
        return sum((row.kutilgan for row in self.rows), ZERO)

    @property
    def tolangan(self) -> Decimal:
        return sum((row.tolangan for row in self.rows), ZERO)

    @property
    def qarz(self) -> Decimal:
        return sum((row.qarz for row in self.rows), ZERO)


class DebtService:
    def __init__(self, repository=None):
        self.repository = repository or QarzRepository()

    def report(
        self, davr: Period, *, guruh_id=None, query: str = "", faqat_qarzdor: bool = True
    ) -> QarzReport:
        rows = []
        for yozilish in self.repository.yozilishlar(davr, guruh_id=guruh_id, query=query):
            row = QarzRow(
                yozilish=yozilish,
                kutilgan=yozilish.chegirmali_narx,
                tolangan=yozilish.tolangan_summa or ZERO,
            )
            if row.qarz > 0 or not faqat_qarzdor:
                rows.append(row)
        return QarzReport(davr=davr, rows=rows)
