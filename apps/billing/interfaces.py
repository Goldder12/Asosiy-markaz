"""Servislar tayanadigan tor interfeyslar (ISP, DIP).

Haqiqiy amalga oshirish — `repositories.py`; testlarda DB'siz soxta (fake) klass beriladi.
O'qish va yozish alohida: faqat o'qiydigan kod (masalan, `reports`) `*Reader` dan boshqasini
bilmaydi.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from datetime import date, datetime
    from decimal import Decimal

    from django.db.models import QuerySet

    from apps.teachers.models import Oqituvchi

    from .models import AuditJurnali, Chiqim, MaoshOperatsiyasi, Tolov


class TolovReader(Protocol):
    def exists_active(self, yozilish, davr: date) -> bool:
        """Shu yozilish uchun shu oyga bekor qilinmagan to'lov bormi."""

    def for_period(self, davr: date) -> QuerySet[Tolov]: ...


class TolovWriter(Protocol):
    def add(self, **fields) -> Tolov:
        """Yaratadi; takroriy bo'lsa (bazadagi UNIQUE) `DuplicatePayment` ko'taradi."""

    def lock(self, pk: int) -> Tolov | None:
        """To'lovni yozish uchun qulflab oladi (`select_for_update`)."""

    def mark_cancelled(self, tolov: Tolov, when: datetime, by, sabab: str) -> None: ...


class TolovStore(TolovReader, TolovWriter, Protocol):
    """PaymentService uchun to'liq kontrakt."""


class LedgerReader(Protocol):
    def balance(self, oqituvchi: Oqituvchi) -> Decimal:
        """`SUM(ledger.summa)`."""

    def rows_for_tolov(self, tolov: Tolov) -> list[MaoshOperatsiyasi]: ...

    def lock_oqituvchi(self, oqituvchi: Oqituvchi) -> None:
        """Bir o'qituvchining balansiga parallel yozuvlarni ketma-ketlashtiradi."""


class LedgerWriter(Protocol):
    def add(self, **fields) -> MaoshOperatsiyasi: ...


class LedgerStore(LedgerReader, LedgerWriter, Protocol):
    """LedgerService uchun to'liq kontrakt."""


class ChiqimWriter(Protocol):
    def add(self, **fields) -> Chiqim: ...


class AuditWriter(Protocol):
    def record(
        self, *, user, amal: str, obyekt_turi: str, obyekt_id: int, tafsilot: dict, vaqt: datetime
    ) -> AuditJurnali: ...
