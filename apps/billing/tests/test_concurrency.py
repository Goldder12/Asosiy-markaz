"""Parallel so'rovlar (BIZ-02, BIZ-11).

Haqiqiy parallellik testi `select_for_update` qo'llab-quvvatlaydigan bazani (PostgreSQL) talab
qiladi — SQLite'da u o'tkazib yuboriladi (u yerda yozuvlar baribir ketma-ket). Takroriy to'lovning
poyga holati `test_payment_service.DuplicateTests` da bazadagi UNIQUE orqali tekshiriladi.
"""

import threading
from decimal import Decimal

from django.db import connection
from django.test import TransactionTestCase, skipUnlessDBFeature

from apps.billing.exceptions import DomainError, InsufficientBalance
from apps.billing.models import Chiqim, Tolov
from apps.core.periods import Period
from apps.core.permissions import Role
from apps.core.testing import make_user

from .factories import (
    balans,
    ledger_sum,
    make_guruh,
    make_yozilish,
    payment_service,
    payout_service,
)

DAVR = Period(2026, 12)


def run_parallel(count, worker):
    """`worker(index)` ni `count` ta oqimda bir vaqtda ishga tushiradi; natijalarni qaytaradi."""
    barrier = threading.Barrier(count)
    results = [None] * count

    def target(index):
        try:
            barrier.wait(timeout=10)
            results[index] = ("ok", worker(index))
        except Exception as exc:  # noqa: BLE001 — natija sifatida qaytariladi
            results[index] = ("xato", exc)
        finally:
            connection.close()

    threads = [threading.Thread(target=target, args=(i,)) for i in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    return results


@skipUnlessDBFeature("has_select_for_update")
class ParallelPayoutTests(TransactionTestCase):
    def test_parallel_maosh_tolovlari_balansdan_oshmaydi(self):
        user = make_user("kassir", Role.KASSIR)
        guruh = make_guruh(narx=Decimal("300000"))
        oqituvchi = guruh.oqituvchi
        yozilish = make_yozilish(guruh)
        payment_service().accept(
            yozilish=yozilish, davr=DAVR, summa=300000, qabul_qilgan=user
        )  # balans 120 000

        def worker(_):
            return payout_service().pay(oqituvchi=oqituvchi, summa=80000, davr=DAVR, tolagan=user)

        results = run_parallel(2, worker)
        statuses = sorted(status for status, _ in results)
        self.assertEqual(statuses, ["ok", "xato"], results)
        failure = next(value for status, value in results if status == "xato")
        self.assertIsInstance(failure, InsufficientBalance)
        self.assertEqual(Chiqim.objects.count(), 1)
        self.assertEqual(balans(oqituvchi), 40000)
        self.assertEqual(balans(oqituvchi), ledger_sum(oqituvchi))


@skipUnlessDBFeature("has_select_for_update")
class ParallelPaymentTests(TransactionTestCase):
    def test_parallel_takroriy_tolovdan_faqat_biri_otadi(self):
        user = make_user("kassir", Role.KASSIR)
        guruh = make_guruh(narx=Decimal("300000"))
        yozilish = make_yozilish(guruh)

        def worker(_):
            return payment_service().accept(
                yozilish=yozilish, davr=DAVR, summa=300000, qabul_qilgan=user
            )

        results = run_parallel(3, worker)
        statuses = sorted(status for status, _ in results)
        self.assertEqual(statuses, ["ok", "xato", "xato"], results)
        for status, value in results:
            if status == "xato":
                self.assertIsInstance(value, DomainError)
        self.assertEqual(Tolov.objects.count(), 1)
        self.assertEqual(balans(guruh.oqituvchi), 120000)
