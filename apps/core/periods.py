"""Oy/yil qiymat obyekti — oy nomlarining BITTA manbai (ARC-07).

Locale (`strftime('%B')`) ishlatilmaydi. "Bugun/joriy oy" — `timezone.localdate()`
(Asia/Tashkent) orqali.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

OY_NOMLARI = (
    "Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
    "Iyul", "Avgust", "Sentyabr", "Oktyabr", "Noyabr", "Dekabr",
)  # fmt: skip


@dataclass(frozen=True, order=True)
class Period:
    yil: int
    oy: int

    def __post_init__(self):
        if not 1 <= self.oy <= 12:
            raise ValueError(f"Oy 1 dan 12 gacha bo'lishi kerak: {self.oy}")

    @property
    def oy_nomi(self) -> str:
        return OY_NOMLARI[self.oy - 1]

    def first_day(self) -> date:
        return date(self.yil, self.oy, 1)

    def shift(self, oylar: int) -> Period:
        """Oldinga (musbat) yoki orqaga (manfiy) siljitilgan davr."""
        index = self.yil * 12 + (self.oy - 1) + oylar
        return Period(index // 12, index % 12 + 1)

    def __str__(self) -> str:
        return f"{self.oy_nomi} {self.yil}"

    @classmethod
    def from_date(cls, d: date) -> Period:
        return cls(d.year, d.month)

    @classmethod
    def today(cls) -> Period:
        from django.utils import timezone

        return cls.from_date(timezone.localdate())
