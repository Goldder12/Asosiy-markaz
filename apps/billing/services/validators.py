"""Servislar uchun umumiy tozalash funksiyalari: summa va davr (bir qoida — bitta joyda, BIZ-06)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from apps.core.exceptions import DomainError
from apps.core.money import MONEY_MAX_DIGITS
from apps.core.periods import Period

from ..exceptions import InvalidAmount

IZOH_MAX_LENGTH = 255


def clean_summa(value, *, label: str = "Summa") -> Decimal:
    """Musbat, butun so'm, chekli son. `float` aralashmaydi: matn orqali `Decimal`ga o'tadi."""
    try:
        summa = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise InvalidAmount(f"{label} son bo'lishi kerak.") from None
    if not summa.is_finite():
        raise InvalidAmount(f"{label} son bo'lishi kerak.")
    if summa <= 0:
        raise InvalidAmount(f"{label} 0 dan katta bo'lishi kerak.")
    if summa != summa.to_integral_value():
        raise InvalidAmount(f"{label} butun so'mda kiritilishi kerak.")
    if summa >= Decimal(10) ** MONEY_MAX_DIGITS:
        raise InvalidAmount(f"{label} juda katta.")
    return summa.quantize(Decimal(1))


def clean_davr(value) -> date:
    """`Period` yoki sana → shu oyning 1-kuni (bazada `davr` doim oyning 1-kuni)."""
    if isinstance(value, Period):
        return value.first_day()
    if isinstance(value, date):  # datetime ham date'ning avlodi
        return Period.from_date(value).first_day()
    raise DomainError("Oy (davr) noto'g'ri ko'rsatilgan.")


def clean_text(value, *, label: str, required: bool = False) -> str:
    text = (value or "").strip()
    if required and not text:
        raise DomainError(f"{label} kiritilmagan.")
    if len(text) > IZOH_MAX_LENGTH:
        raise DomainError(f"{label} {IZOH_MAX_LENGTH} belgidan oshmasligi kerak.")
    return text
