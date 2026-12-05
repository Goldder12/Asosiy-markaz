"""Dashboard: selektorlar natijasini bitta obyektga yig'adi va diagramma uchun JSON tayyorlaydi."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from apps.core.clock import Clock, SystemClock
from apps.core.periods import Period

from .selectors import (
    GroupFill,
    GroupFillSelector,
    GroupRevenue,
    MonthRevenue,
    RevenueSelector,
    SubjectRevenue,
)

TOP_N = 10


def _int(value: Decimal) -> int:
    return int(value)  # pul butun so'mda (decimal_places=0) — JSON uchun int


@dataclass
class Dashboard:
    dan: Period
    gacha: Period
    jami: dict
    bugun: dict
    oylik: list[MonthRevenue]
    fanlar: list[SubjectRevenue]
    guruhlar: list[GroupRevenue]
    toqlik: list[GroupFill]
    qarz: object  # billing QarzReport (gacha oyi uchun)
    qarz_guruhlar: list[tuple[str, Decimal]] = field(default_factory=list)

    def chart_data(self) -> dict:
        top_guruh = self.guruhlar[:TOP_N]
        return {
            "davr": {
                "dan": f"{self.dan.yil:04d}-{self.dan.oy:02d}",
                "gacha": f"{self.gacha.yil:04d}-{self.gacha.oy:02d}",
                "qarz_oyi": str(self.gacha),
            },
            "oylik": {
                "labels": [str(m.davr) for m in self.oylik],
                "tushum": [_int(m.jami) for m in self.oylik],
                "soni": [m.soni for m in self.oylik],
            },
            "fan": {
                "labels": [f.fan for f in self.fanlar],
                "tushum": [_int(f.jami) for f in self.fanlar],
            },
            "guruh": {
                "labels": [g.guruh for g in top_guruh],
                "tushum": [_int(g.jami) for g in top_guruh],
            },
            "qarz": {
                "labels": [nomi for nomi, _ in self.qarz_guruhlar],
                "qarz": [_int(summa) for _, summa in self.qarz_guruhlar],
            },
            "toqlik": {
                "labels": [r.guruh for r in self.toqlik],
                "foiz": [r.foiz for r in self.toqlik],
            },
        }


class DashboardBuilder:
    def __init__(
        self,
        revenue: RevenueSelector | None = None,
        fill: GroupFillSelector | None = None,
        clock: Clock | None = None,
    ):
        self.clock = clock or SystemClock()
        self.revenue = revenue or RevenueSelector(self.clock)
        self.fill = fill or GroupFillSelector()

    def build(self, dan: Period, gacha: Period) -> Dashboard:
        report = self.fill.debt_service.report(gacha, faqat_qarzdor=False)
        debts: dict[str, Decimal] = {}
        for row in report.rows:
            if row.qarz > 0:
                nomi = row.yozilish.guruh.nomi
                debts[nomi] = debts.get(nomi, Decimal(0)) + row.qarz
        qarz_guruhlar = sorted(debts.items(), key=lambda item: (-item[1], item[0]))[:TOP_N]
        return Dashboard(
            dan=dan,
            gacha=gacha,
            jami=self.revenue.total(dan, gacha),
            bugun=self.revenue.for_day(),
            oylik=self.revenue.monthly(dan, gacha),
            fanlar=self.revenue.by_subject(dan, gacha),
            guruhlar=self.revenue.by_group(dan, gacha),
            toqlik=self.fill.rows(gacha, report=report),
            qarz=report,
            qarz_guruhlar=qarz_guruhlar,
        )
