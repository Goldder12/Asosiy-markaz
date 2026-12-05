"""Testlar uchun yordamchilar (test_*.py emas — avtomatik yig'ilmaydi)."""

from datetime import date
from decimal import Decimal

from apps.billing.models import Tolov
from apps.billing.services import LedgerService, PaymentService, PayoutService
from apps.core.testing import FixedClock
from apps.courses.tests.factories import (  # noqa: F401  (testlar shu yerdan oladi)
    make_guruh,
    make_oqituvchi,
    make_oquvchi,
    make_yozilish,
)
from apps.teachers.models import Oqituvchi

DEC = date(2026, 12, 1)
NOV = date(2026, 11, 1)


def make_tolov(yozilish, user, davr=DEC, summa=Decimal("300000"), **extra):
    """Servisni chetlab o'tadi (faqat model/cheklov testlari uchun): ledger YOZILMAYDI."""
    return Tolov.objects.create(
        yozilish=yozilish, davr=davr, summa=summa, qabul_qilgan=user, **extra
    )


def make_teacher(ism="Foizli", foiz="40"):
    return Oqituvchi.objects.create(ism=ism, telefon="+998901234567", foiz=Decimal(foiz))


def payment_service(clock=None) -> PaymentService:
    return PaymentService(clock=clock or FixedClock())


def payout_service(clock=None) -> PayoutService:
    return PayoutService(clock=clock or FixedClock())


def balans(oqituvchi) -> Decimal:
    """Ma'lumotlar bazasidan yangidan (xotiradagi nusxa emas)."""
    return Oqituvchi.objects.get(pk=oqituvchi.pk).balans


def ledger_sum(oqituvchi) -> Decimal:
    """Mustaqil hisob: jurnal yozuvlarini Python'da qo'shadi (SUM bilan solishtirish uchun)."""
    from apps.billing.models import MaoshOperatsiyasi

    rows = MaoshOperatsiyasi.objects.filter(oqituvchi=oqituvchi)
    return sum((row.summa for row in rows), Decimal(0))


__all__ = [
    "DEC",
    "NOV",
    "LedgerService",
    "balans",
    "ledger_sum",
    "make_guruh",
    "make_oqituvchi",
    "make_oquvchi",
    "make_teacher",
    "make_tolov",
    "make_yozilish",
    "payment_service",
    "payout_service",
]
