"""Kompozitsiya ildizi: servislarni qismlardan yig'adi (DIP). View'lar faqat shu funksiyalarni
chaqiradi; ulush qoidasini o'zgartirish uchun `share=` ni shu yerda almashtirish yetarli."""

from apps.core.clock import SystemClock

from .policies import PercentShare
from .repositories import AuditRepository, ChiqimRepository, LedgerRepository, TolovRepository
from .services import DebtService, LedgerService, PaymentService, PayoutService


def ledger_service() -> LedgerService:
    return LedgerService(LedgerRepository())


def payment_service() -> PaymentService:
    return PaymentService(
        tolovlar=TolovRepository(),
        ledger=ledger_service(),
        share=PercentShare(),
        clock=SystemClock(),
        audit=AuditRepository(),
    )


def payout_service() -> PayoutService:
    return PayoutService(
        ledger=ledger_service(),
        chiqimlar=ChiqimRepository(),
        clock=SystemClock(),
        audit=AuditRepository(),
    )


def debt_service() -> DebtService:
    return DebtService()
