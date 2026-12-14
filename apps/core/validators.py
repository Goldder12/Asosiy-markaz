"""Telefon va foiz validatorlari."""

import re
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError

_ALLOWED_CHARS = re.compile(r"[^\d\s()+-]")
PHONE_ERROR = "Telefon raqami +998XXXXXXXXX ko'rinishida bo'lishi kerak."


def normalize_phone(value: str) -> str | None:
    """`+998XXXXXXXXX` ko'rinishiga keltiradi; yaroqsiz bo'lsa None.

    Qabul qilinadi: `+998 90 123-45-67`, `998901234567`, `901234567`.
    """
    raw = (value or "").strip()
    if not raw or _ALLOWED_CHARS.search(raw):
        return None
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 9:
        digits = "998" + digits
    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits
    return None


def validate_phone(value: str) -> None:
    if normalize_phone(value) is None:
        raise ValidationError(PHONE_ERROR, code="invalid_phone")


def validate_percent(value) -> None:
    """0 dan 100 gacha (ikkalasi ham kiradi)."""
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValidationError("Foiz son bo'lishi kerak.", code="invalid_percent") from None
    if not Decimal(0) <= number <= Decimal(100):
        raise ValidationError("Foiz 0 dan 100 gacha bo'lishi kerak.", code="invalid_percent")
