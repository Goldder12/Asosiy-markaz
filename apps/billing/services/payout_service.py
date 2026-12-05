"""O'qituvchiga maosh to'lash (chiqim). Balansdan oshiq to'lab bo'lmaydi (BIZ-02)."""

from __future__ import annotations

from django.db import transaction

from apps.core.clock import Clock, SystemClock
from apps.core.money import format_som

from ..exceptions import InsufficientBalance
from ..interfaces import AuditWriter, ChiqimWriter
from ..models import AuditJurnali
from ..repositories import AuditRepository, ChiqimRepository
from .ledger_service import LedgerService
from .validators import clean_davr, clean_summa, clean_text

Amal = AuditJurnali.Amal


class PayoutService:
    def __init__(
        self,
        ledger: LedgerService | None = None,
        chiqimlar: ChiqimWriter | None = None,
        clock: Clock | None = None,
        audit: AuditWriter | None = None,
    ):
        self._ledger = ledger or LedgerService()
        self._chiqimlar = chiqimlar or ChiqimRepository()
        self._clock = clock or SystemClock()
        self._audit = audit or AuditRepository()

    @transaction.atomic
    def pay(self, *, oqituvchi, summa, davr, tolagan, izoh: str = ""):
        """Maoshni to'laydi: o'qituvchi qatori qulflanadi → balans tekshiriladi → chiqim + ledger.

        Qulf tufayli ikki parallel so'rov bir balansni ikki marta o'qiy olmaydi (lost update yo'q).
        """
        summa = clean_summa(summa)
        davr = clean_davr(davr)
        izoh = clean_text(izoh, label="Izoh")

        self._ledger.lock(oqituvchi)
        balans = self._ledger.balance(oqituvchi)
        if summa > balans:
            raise InsufficientBalance(
                f"Balans yetarli emas: qoldiq {format_som(balans)}, "
                f"to'lanmoqchi {format_som(summa)}."
            )

        now = self._clock.now()
        chiqim = self._chiqimlar.add(
            oqituvchi=oqituvchi, summa=summa, davr=davr, sana=now, tolagan=tolagan, izoh=izoh
        )
        self._ledger.record_payout(oqituvchi, summa, chiqim=chiqim, davr=davr, izoh=izoh)
        self._audit.record(
            user=tolagan,
            amal=Amal.MAOSH_TOLASH,
            obyekt_turi="chiqim",
            obyekt_id=chiqim.pk,
            tafsilot={
                "oqituvchi": oqituvchi.pk,
                "summa": str(summa),
                "davr": davr.isoformat(),
                "balans_oldin": str(balans),
            },
            vaqt=now,
        )
        return chiqim
