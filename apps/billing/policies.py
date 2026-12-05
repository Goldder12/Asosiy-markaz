"""O'qituvchi ulushi qoidasi (strategiya).

Yangi qoida (qat'iy, pog'onali) mavjud kodga tegmasdan qo'shiladi: `ShareCalculator`
kontraktiga mos yangi klass yoziladi va `container.py` da almashtiriladi.
"""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Protocol

from apps.core.money import round_money

if TYPE_CHECKING:
    from apps.teachers.models import Oqituvchi


class ShareCalculator(Protocol):
    def for_teacher(self, oqituvchi: Oqituvchi, summa: Decimal) -> Decimal:
        """O'qituvchining `summa` dan ulushi (butun so'm)."""


class PercentShare:
    """Ulush = summa × foiz / 100, butun so'mgacha yaxlitlanadi (ROUND_HALF_UP).

    Faqat `Decimal`: `float` aralashmaydi (BIZ-09), `int()` bilan kesib tashlanmaydi.
    """

    def for_teacher(self, oqituvchi: Oqituvchi, summa: Decimal) -> Decimal:
        foiz = Decimal(str(oqituvchi.foiz))
        return round_money(Decimal(summa) * foiz / Decimal(100))
