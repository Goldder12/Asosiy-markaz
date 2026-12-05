from decimal import Decimal

from django.test import TestCase

from apps.billing.exceptions import DomainError, InsufficientBalance, InvalidAmount
from apps.billing.models import AuditJurnali, Chiqim, MaoshOperatsiyasi
from apps.billing.services import LedgerService
from apps.core.periods import Period
from apps.core.permissions import Role
from apps.core.testing import FixedClock, make_user
from apps.teachers.models import Oqituvchi

from .factories import (
    DEC,
    balans,
    ledger_sum,
    make_guruh,
    make_oquvchi,
    make_yozilish,
    payment_service,
    payout_service,
)

Turi = MaoshOperatsiyasi.Turi
DAVR = Period(2026, 12)


class PayoutTests(TestCase):
    def setUp(self):
        self.user = make_user("kassir", Role.KASSIR)
        self.guruh = make_guruh(narx=Decimal("300000"))
        self.oqituvchi = self.guruh.oqituvchi  # foiz 40
        self.clock = FixedClock()
        self.payments = payment_service(self.clock)
        self.payouts = payout_service(self.clock)
        self.yozilish = make_yozilish(self.guruh)

    def accept(self, summa=300000, davr=DAVR, yozilish=None):
        return self.payments.accept(
            yozilish=yozilish or self.yozilish, davr=davr, summa=summa, qabul_qilgan=self.user
        )

    def pay(self, summa, **extra):
        return self.payouts.pay(
            oqituvchi=self.oqituvchi, summa=summa, davr=DAVR, tolagan=self.user, **extra
        )

    def test_maosh_tolash_balansdan_ayiradi(self):
        self.accept()  # balans 120 000
        chiqim = self.pay(50000, izoh="Avans")
        self.assertEqual(balans(self.oqituvchi), 70000)
        chiqim = Chiqim.objects.get(pk=chiqim.pk)
        self.assertEqual(chiqim.summa, 50000)
        self.assertEqual(chiqim.davr, DEC)
        self.assertEqual(chiqim.sana, self.clock.now())
        self.assertEqual(chiqim.tolagan, self.user)
        self.assertEqual(chiqim.izoh, "Avans")

    def test_jurnalda_manfiy_tolangan_yozuv_chiqimga_bog_langan(self):
        self.accept()
        chiqim = self.pay(50000)
        row = MaoshOperatsiyasi.objects.get(turi=Turi.TOLANGAN)
        self.assertEqual(row.summa, -50000)
        self.assertEqual(row.chiqim, chiqim)
        self.assertEqual(row.oqituvchi, self.oqituvchi)

    def test_balansdan_oshsa_rad_etiladi(self):
        self.accept()
        with self.assertRaises(InsufficientBalance) as ctx:
            self.pay(120001)
        self.assertIn("120 000", str(ctx.exception))
        self.assertEqual(Chiqim.objects.count(), 0)
        self.assertEqual(MaoshOperatsiyasi.objects.filter(turi=Turi.TOLANGAN).count(), 0)
        self.assertEqual(balans(self.oqituvchi), 120000)

    def test_butun_balansni_tolash_mumkin(self):
        self.accept()
        self.pay(120000)
        self.assertEqual(balans(self.oqituvchi), 0)
        with self.assertRaises(InsufficientBalance):
            self.pay(1)

    def test_balans_nol_bo_lsa_rad_etiladi(self):
        with self.assertRaises(InsufficientBalance):
            self.pay(1)

    def test_ketma_ket_tolovlar_balansdan_oshmaydi(self):
        self.accept()
        self.pay(100000)
        with self.assertRaises(InsufficientBalance):
            self.pay(30000)  # qoldiq 20 000
        self.pay(20000)
        self.assertEqual(balans(self.oqituvchi), 0)

    def test_nol_manfiy_noto_g_ri_summa(self):
        self.accept()
        for summa in (0, -1, "abc", None, "10.5"):
            with self.subTest(summa=summa), self.assertRaises(InvalidAmount):
                self.pay(summa)
        self.assertEqual(Chiqim.objects.count(), 0)

    def test_noto_g_ri_davr(self):
        self.accept()
        with self.assertRaises(DomainError):
            self.payouts.pay(oqituvchi=self.oqituvchi, summa=1, davr=None, tolagan=self.user)

    def test_audit_yoziladi(self):
        self.accept()
        chiqim = self.pay(50000)
        audit = AuditJurnali.objects.get(amal=AuditJurnali.Amal.MAOSH_TOLASH)
        self.assertEqual(audit.foydalanuvchi, self.user)
        self.assertEqual((audit.obyekt_turi, audit.obyekt_id), ("chiqim", chiqim.pk))
        self.assertEqual(audit.tafsilot["balans_oldin"], "120000")

    def test_arxivdagi_oqituvchiga_ham_qoldiq_tolanadi(self):
        self.accept()
        Oqituvchi.objects.filter(pk=self.oqituvchi.pk).update(faol=False)
        self.oqituvchi.refresh_from_db()
        self.pay(120000)
        self.assertEqual(balans(self.oqituvchi), 0)


class LedgerInvariantTests(TestCase):
    """Qabul mezoni 1: har qanday o'zgarishdan keyin `balans == SUM(ledger)`."""

    def setUp(self):
        self.user = make_user("kassir", Role.KASSIR)
        self.guruh = make_guruh(narx=Decimal("300000"))
        self.oqituvchi = self.guruh.oqituvchi
        self.clock = FixedClock()
        self.payments = payment_service(self.clock)
        self.payouts = payout_service(self.clock)

    def check(self):
        self.assertEqual(balans(self.oqituvchi), ledger_sum(self.oqituvchi))
        self.assertEqual(LedgerService().balance(self.oqituvchi), ledger_sum(self.oqituvchi))

    def test_murakkab_ketma_ketlik(self):
        students = [
            make_yozilish(self.guruh, oquvchi=make_oquvchi(f"Ism{i}", f"Fam{i}")) for i in range(3)
        ]
        self.check()
        tolovlar = []
        for i, yozilish in enumerate(students):
            tolovlar.append(
                self.payments.accept(
                    yozilish=yozilish,
                    davr=Period(2026, 10 + i),
                    summa=100000 * (i + 1),
                    qabul_qilgan=self.user,
                )
            )
            self.check()
        self.payouts.pay(
            oqituvchi=self.oqituvchi, summa=50000, davr=Period(2026, 12), tolagan=self.user
        )
        self.check()
        self.payments.cancel(tolovlar[1], sabab="Xato", bekor_qilgan=self.user)
        self.check()
        self.payments.accept(
            yozilish=students[1], davr=Period(2026, 11), summa=150000, qabul_qilgan=self.user
        )
        self.check()
        # 100k·40% + 150k·40% + 300k·40% − 50k = 40k + 60k + 120k − 50k
        self.assertEqual(balans(self.oqituvchi), 170000)

    def test_oqituvchi_balans_xossasi_ledgerdan(self):
        self.assertEqual(self.oqituvchi.balans, Decimal(0))
        yozilish = make_yozilish(self.guruh)
        self.payments.accept(
            yozilish=yozilish, davr=Period(2026, 12), summa=300000, qabul_qilgan=self.user
        )
        self.assertEqual(self.oqituvchi.balans, 120000)
