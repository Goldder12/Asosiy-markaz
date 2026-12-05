"""Ledger (maosh jurnali) bilan ishlash: hisoblash, storno, balans.

Balans HECH QACHON alohida saqlanmaydi — har doim `SUM(ledger.summa)`. Yozuv o'zgarmaydi va
o'chirilmaydi: xato bo'lsa teskari (storno) yozuv qo'shiladi.
"""

from __future__ import annotations

from decimal import Decimal

from ..interfaces import LedgerStore
from ..models import MaoshOperatsiyasi
from ..repositories import LedgerRepository

Turi = MaoshOperatsiyasi.Turi


class LedgerService:
    def __init__(self, repository: LedgerStore | None = None):
        self.repository = repository or LedgerRepository()

    def accrue(self, oqituvchi, summa: Decimal, *, tolov, davr, izoh: str = ""):
        """To'lovdan o'qituvchi ulushini hisoblaydi. Ulush 0 bo'lsa (foiz 0) yozuv qo'shilmaydi."""
        if summa <= 0:
            return None
        return self.repository.add(
            oqituvchi=oqituvchi,
            turi=Turi.HISOBLANGAN,
            summa=summa,
            tolov=tolov,
            davr=davr,
            izoh=izoh,
        )

    def reverse_for(self, tolov, *, izoh: str = "") -> list:
        """To'lov bo'yicha hisoblangan ulushni teskari (storno) yozuv bilan qaytaradi.

        Qayta chaqirilsa ham ikkinchi marta ayirmaydi: to'lovning sof yig'indisi 0 bo'lsa — hech
        narsa qo'shilmaydi. Qaytariladigan o'qituvchi — to'lov paytida ulush yozilgan o'qituvchi
        (guruh o'qituvchisi keyin almashgan bo'lsa ham).
        """
        net: dict[int, Decimal] = {}
        info: dict[int, tuple] = {}
        for row in self.repository.rows_for_tolov(tolov):
            net[row.oqituvchi_id] = net.get(row.oqituvchi_id, Decimal(0)) + row.summa
            info[row.oqituvchi_id] = (row.oqituvchi, row.davr)
        created = []
        for oqituvchi_id, summa in net.items():
            if summa == 0:
                continue
            oqituvchi, davr = info[oqituvchi_id]
            created.append(
                self.repository.add(
                    oqituvchi=oqituvchi,
                    turi=Turi.STORNO,
                    summa=-summa,
                    tolov=tolov,
                    davr=davr,
                    izoh=izoh,
                )
            )
        return created

    def record_payout(self, oqituvchi, summa: Decimal, *, chiqim, davr, izoh: str = ""):
        """Maosh to'lovi: balansdan ayiriladi (ledger'da manfiy yozuv)."""
        return self.repository.add(
            oqituvchi=oqituvchi,
            turi=Turi.TOLANGAN,
            summa=-summa,
            chiqim=chiqim,
            davr=davr,
            izoh=izoh,
        )

    def balance(self, oqituvchi) -> Decimal:
        return self.repository.balance(oqituvchi)

    def lock(self, oqituvchi) -> None:
        self.repository.lock_oqituvchi(oqituvchi)
