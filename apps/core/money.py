"""Yagona pul maydoni va yaxlitlash qoidasi (BIZ-09). Pul so'mda, kasrsiz."""

from decimal import ROUND_HALF_UP, Decimal

from django.db import models

MONEY_MAX_DIGITS = 12
MONEY_DECIMAL_PLACES = 0


def round_money(value) -> Decimal:
    """Butun so'mgacha yaxlitlash (0.5 yuqoriga)."""
    return Decimal(value).quantize(Decimal(1), rounding=ROUND_HALF_UP)


def format_som(value) -> str:
    """250000 → '250 000 so'm'. Yaroqsiz qiymatda `InvalidOperation`/`TypeError`/`ValueError`."""
    return f"{round_money(value):,.0f}".replace(",", " ") + " so'm"


class MoneyField(models.DecimalField):
    """DecimalField(12, 0). Migratsiyalarda standart parametrlar yozilmaydi."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("max_digits", MONEY_MAX_DIGITS)
        kwargs.setdefault("decimal_places", MONEY_DECIMAL_PLACES)
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        if kwargs.get("max_digits") == MONEY_MAX_DIGITS:
            del kwargs["max_digits"]
        if kwargs.get("decimal_places") == MONEY_DECIMAL_PLACES:
            del kwargs["decimal_places"]
        return name, path, args, kwargs
