"""To'lov qabul qilish va bekor qilish (storno). Modelning `save()` da yon ta'sir yo'q (BIZ-01).

Tahrir yo'q: xato to'lov bekor qilinadi (balans teskari yozuv bilan tuzatiladi), so'ng yangisi
qabul qilinadi — shunda ulush ikki marta hisoblanmaydi.
"""

from __future__ import annotations

from decimal import Decimal

from django.db import IntegrityError, transaction

from apps.core.clock import Clock, SystemClock
from apps.core.exceptions import DomainError
from apps.core.periods import Period
from apps.courses.models import Yozilish

from ..exceptions import AlreadyCancelled, DuplicatePayment, InvalidPayment
from ..interfaces import AuditWriter, TolovStore
from ..models import AuditJurnali
from ..policies import PercentShare, ShareCalculator
from ..repositories import AuditRepository, TolovRepository
from .ledger_service import LedgerService
from .validators import clean_davr, clean_summa, clean_text

Amal = AuditJurnali.Amal


class PaymentService:
    def __init__(
        self,
        tolovlar: TolovStore | None = None,
        ledger: LedgerService | None = None,
        share: ShareCalculator | None = None,
        clock: Clock | None = None,
        audit: AuditWriter | None = None,
    ):
        self._tolovlar = tolovlar or TolovRepository()
        self._ledger = ledger or LedgerService()
        self._share = share or PercentShare()
        self._clock = clock or SystemClock()
        self._audit = audit or AuditRepository()

    @transaction.atomic
    def accept(self, *, yozilish, davr, summa, qabul_qilgan, izoh: str = ""):
        """To'lovni qabul qiladi va o'qituvchi ulushini ledger'ga yozadi (bitta tranzaksiya)."""
        summa = clean_summa(summa)
        davr = clean_davr(davr)
        izoh = clean_text(izoh, label="Izoh")
        self._ensure_acceptable(yozilish)
        if self._tolovlar.exists_active(yozilish, davr):
            raise DuplicatePayment(Period.from_date(davr))

        now = self._clock.now()
        try:
            # Poyga: UNIQUE cheklov buzilsa — ichki savepoint, tashqi tranzaksiya buzilmaydi.
            with transaction.atomic():
                tolov = self._tolovlar.add(
                    yozilish=yozilish,
                    davr=davr,
                    summa=summa,
                    tolangan_vaqt=now,
                    qabul_qilgan=qabul_qilgan,
                    izoh=izoh,
                )
        except IntegrityError as exc:
            raise DuplicatePayment(Period.from_date(davr)) from exc
        oqituvchi = yozilish.guruh.oqituvchi
        ulush = self._share.for_teacher(oqituvchi, summa)
        self._ledger.accrue(
            oqituvchi, ulush, tolov=tolov, davr=davr, izoh=f"{Period.from_date(davr)} to'lovidan"
        )
        self._audit.record(
            user=qabul_qilgan,
            amal=Amal.TOLOV_QABUL,
            obyekt_turi="tolov",
            obyekt_id=tolov.pk,
            tafsilot={
                "yozilish": yozilish.pk,
                "davr": davr.isoformat(),
                "summa": str(summa),
                "oqituvchi": oqituvchi.pk,
                "ulush": str(ulush),
            },
            vaqt=now,
        )
        return tolov

    @transaction.atomic
    def cancel(self, tolov, *, sabab: str, bekor_qilgan):
        """To'lovni bekor qiladi (o'chirmaydi): ulush storno bilan qaytariladi. Sabab majburiy."""
        sabab = clean_text(sabab, label="Bekor qilish sababi", required=True)
        locked = self._tolovlar.lock(tolov.pk)
        if locked is None:
            raise DomainError("To'lov topilmadi.")
        if locked.bekor_qilingan is not None:
            raise AlreadyCancelled()

        now = self._clock.now()
        self._tolovlar.mark_cancelled(locked, now, bekor_qilgan, sabab)
        storno = self._ledger.reverse_for(locked, izoh=f"Bekor qilindi: {sabab}"[:255])
        self._audit.record(
            user=bekor_qilgan,
            amal=Amal.TOLOV_BEKOR,
            obyekt_turi="tolov",
            obyekt_id=locked.pk,
            tafsilot={
                "sabab": sabab,
                "summa": str(locked.summa),
                "davr": locked.davr.isoformat(),
                "storno": str(sum((row.summa for row in storno), Decimal(0))),
            },
            vaqt=now,
        )
        # Chaqiruvchining nusxasi ham yangi holatni ko'rsin.
        tolov.bekor_qilingan = locked.bekor_qilingan
        tolov.bekor_qilgan = locked.bekor_qilgan
        tolov.bekor_sababi = locked.bekor_sababi
        return locked

    @staticmethod
    def _ensure_acceptable(yozilish) -> None:
        """BIZ-06: faqat guruhda HOZIR bo'lgan (faol yozilishli) o'quvchidan to'lov olinadi."""
        if yozilish.holat != Yozilish.Holat.FAOL:
            raise InvalidPayment(
                "Faqat guruhdagi faol o'quvchidan to'lov qabul qilinadi "
                f"(yozilish holati: {yozilish.get_holat_display()})."
            )
