"""Hisobotlar uchun so'rovlar — FAQAT O'QIYDI (ARC-05: ORM faqat shu yerda, view'larda emas).

Barcha diagramma/jadval BIR XIL davr oralig'ini oladi (BUG-13); oylar `davr` (sana) bo'yicha
xronologik tartiblanadi, to'lov bo'lmagan oylar 0 bilan to'ldiriladi (alifbo tartibi yo'q).
Tushum = bekor qilinmagan to'lovlar yig'indisi.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db.models import Count, Sum

from apps.billing.models import Tolov
from apps.billing.repositories import TolovRepository
from apps.core.clock import Clock, SystemClock
from apps.core.periods import Period
from apps.courses.models import Guruh, Yozilish

ZERO = Decimal(0)
DEFAULT_MONTHS = 12
MAX_MONTHS = 36


def default_range(today: date) -> tuple[Period, Period]:
    """Oxirgi 12 oy (joriy oy bilan)."""
    end = Period.from_date(today)
    return end.shift(-(DEFAULT_MONTHS - 1)), end


def span(dan: Period, gacha: Period) -> int:
    """`dan` dan `gacha` gacha oylar soni (ikkalasi ham kiradi)."""
    return (gacha.yil * 12 + gacha.oy) - (dan.yil * 12 + dan.oy) + 1


def _money(value) -> Decimal:
    return ZERO if value is None else value


@dataclass(frozen=True)
class MonthRevenue:
    davr: Period
    jami: Decimal
    soni: int


@dataclass(frozen=True)
class GroupRevenue:
    guruh_id: int
    guruh: str
    fan: str
    jami: Decimal
    soni: int


@dataclass(frozen=True)
class SubjectRevenue:
    fan: str
    jami: Decimal
    soni: int


@dataclass(frozen=True)
class GroupMonthRevenue:
    davr: Period
    fan: str
    guruh: str
    soni: int
    jami: Decimal


@dataclass(frozen=True)
class GroupFill:
    """Guruh to'liqligi: shu oy uchun yig'ilgan to'lov ulushi va to'liq to'laganlar soni."""

    guruh_id: int
    guruh: str
    fan: str
    oqituvchi: str
    oquvchilar: int  # faol yozilishlar
    toxtatilgan: int
    tolagan: int  # shu oyni to'liq to'lagan faol o'quvchilar
    kutilgan: Decimal
    tolangan: Decimal  # kutilgandan oshgani hisobga olinmaydi

    @property
    def foiz(self) -> int:
        if self.kutilgan <= 0:
            return 0
        return int(self.tolangan * 100 / self.kutilgan)


class RevenueSelector:
    """Tushum: oy / guruh / fan bo'yicha."""

    def __init__(self, clock: Clock | None = None):
        self.clock = clock or SystemClock()

    @staticmethod
    def _tolovlar(dan: Period, gacha: Period):
        return Tolov.objects.filter(
            bekor_qilingan__isnull=True,
            davr__gte=dan.first_day(),
            davr__lte=gacha.first_day(),
        )

    def monthly(self, dan: Period, gacha: Period) -> list[MonthRevenue]:
        rows = {
            row["davr"]: row
            for row in self._tolovlar(dan, gacha)
            .values("davr")
            .annotate(jami=Sum("summa"), soni=Count("pk"))
        }
        result, period = [], dan
        while period <= gacha:
            row = rows.get(period.first_day())
            jami = _money(row["jami"]) if row else ZERO
            result.append(MonthRevenue(period, jami, row["soni"] if row else 0))
            period = period.shift(1)
        return result

    def by_group(self, dan: Period, gacha: Period) -> list[GroupRevenue]:
        rows = (
            self._tolovlar(dan, gacha)
            .values("yozilish__guruh_id", "yozilish__guruh__nomi", "yozilish__guruh__fan__nomi")
            .annotate(jami=Sum("summa"), soni=Count("pk"))
            .order_by("-jami", "yozilish__guruh__nomi")
        )
        return [
            GroupRevenue(
                r["yozilish__guruh_id"],
                r["yozilish__guruh__nomi"],
                r["yozilish__guruh__fan__nomi"],
                _money(r["jami"]),
                r["soni"],
            )
            for r in rows
        ]

    def by_subject(self, dan: Period, gacha: Period) -> list[SubjectRevenue]:
        rows = (
            self._tolovlar(dan, gacha)
            .values("yozilish__guruh__fan__nomi")
            .annotate(jami=Sum("summa"), soni=Count("pk"))
            .order_by("-jami", "yozilish__guruh__fan__nomi")
        )
        return [
            SubjectRevenue(r["yozilish__guruh__fan__nomi"], _money(r["jami"]), r["soni"])
            for r in rows
        ]

    def monthly_by_group(self, dan: Period, gacha: Period) -> list[GroupMonthRevenue]:
        rows = (
            self._tolovlar(dan, gacha)
            .values("davr", "yozilish__guruh__fan__nomi", "yozilish__guruh__nomi")
            .annotate(jami=Sum("summa"), soni=Count("pk"))
            .order_by("davr", "yozilish__guruh__fan__nomi", "yozilish__guruh__nomi")
        )
        return [
            GroupMonthRevenue(
                Period.from_date(r["davr"]),
                r["yozilish__guruh__fan__nomi"],
                r["yozilish__guruh__nomi"],
                r["soni"],
                _money(r["jami"]),
            )
            for r in rows
        ]

    def total(self, dan: Period, gacha: Period) -> dict:
        result = self._tolovlar(dan, gacha).aggregate(jami=Sum("summa"), soni=Count("pk"))
        return {"jami": _money(result["jami"]), "soni": int(result["soni"] or 0)}

    def for_day(self, day: date | None = None) -> dict:
        """Bugungi tushum: to'langan SANA bo'yicha, Toshkent vaqti (BIZ-14, BUG-10)."""
        day = day or self.clock.today()
        repo = TolovRepository()
        return repo.total(repo.between(Tolov.objects.all(), day, day))


class GroupFillSelector:
    """Guruh to'liqligi: faol guruhlar × tanlangan oy (qarz hisobotidan)."""

    def __init__(self, debt_service=None):
        self._debt_service = debt_service

    @property
    def debt_service(self):
        if self._debt_service is None:
            from apps.billing.services import DebtService

            self._debt_service = DebtService()
        return self._debt_service

    def rows(self, period: Period, report=None) -> list[GroupFill]:
        report = report or self.debt_service.report(period, faqat_qarzdor=False)
        sums: dict[int, dict] = {}
        for row in report.rows:
            item = sums.setdefault(
                row.yozilish.guruh_id,
                {"oquvchilar": 0, "tolagan": 0, "kutilgan": ZERO, "tolangan": ZERO},
            )
            item["oquvchilar"] += 1
            item["tolagan"] += 1 if row.qarz == 0 else 0
            item["kutilgan"] += row.kutilgan
            item["tolangan"] += min(row.tolangan, row.kutilgan)

        paused = dict(
            Yozilish.objects.filter(holat=Yozilish.Holat.TOXTATILGAN)
            .values_list("guruh_id")
            .annotate(n=Count("pk"))
        )
        result = []
        for guruh in Guruh.objects.filter(faol=True).select_related("fan", "oqituvchi"):
            item = sums.get(guruh.pk, {})
            result.append(
                GroupFill(
                    guruh_id=guruh.pk,
                    guruh=guruh.nomi,
                    fan=guruh.fan.nomi,
                    oqituvchi=guruh.oqituvchi.ism,
                    oquvchilar=item.get("oquvchilar", 0),
                    toxtatilgan=paused.get(guruh.pk, 0),
                    tolagan=item.get("tolagan", 0),
                    kutilgan=item.get("kutilgan", ZERO),
                    tolangan=item.get("tolangan", ZERO),
                )
            )
        return sorted(result, key=lambda r: (r.guruh.casefold(), r.guruh_id))
