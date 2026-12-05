from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from django.test import TestCase

from apps.billing.exceptions import (
    AlreadyCancelled,
    DomainError,
    DuplicatePayment,
    InvalidAmount,
    InvalidPayment,
)
from apps.billing.models import AuditJurnali, MaoshOperatsiyasi, Tolov
from apps.billing.repositories import TolovRepository
from apps.billing.services import PaymentService
from apps.core.periods import Period
from apps.core.permissions import Role
from apps.core.testing import FixedClock, make_user
from apps.courses.models import Guruh
from apps.courses.services import YozilishService

from .factories import (
    DEC,
    balans,
    ledger_sum,
    make_guruh,
    make_oquvchi,
    make_teacher,
    make_yozilish,
    payment_service,
    payout_service,
)

Turi = MaoshOperatsiyasi.Turi
DAVR = Period(2026, 12)


class PaymentTestBase(TestCase):
    def setUp(self):
        self.user = make_user("kassir", Role.KASSIR)
        self.admin = make_user("admin", Role.ADMIN)
        self.guruh = make_guruh(narx=Decimal("300000"))  # o'qituvchi foizi 40
        self.oqituvchi = self.guruh.oqituvchi
        self.yozilish = make_yozilish(self.guruh)
        self.clock = FixedClock()
        self.service = payment_service(self.clock)

    def accept(self, summa=300000, davr=DAVR, yozilish=None, **extra):
        return self.service.accept(
            yozilish=yozilish or self.yozilish,
            davr=davr,
            summa=summa,
            qabul_qilgan=self.user,
            **extra,
        )

    def cancel(self, tolov, sabab="Xato kiritilgan"):
        return self.service.cancel(tolov, sabab=sabab, bekor_qilgan=self.admin)


class AcceptTests(PaymentTestBase):
    def test_oddiy_tolov(self):
        tolov = self.accept()
        tolov = Tolov.objects.get(pk=tolov.pk)
        self.assertEqual(tolov.summa, 300000)
        self.assertEqual(tolov.davr, DEC)  # oyning 1-kuni
        self.assertEqual(tolov.tolangan_vaqt, self.clock.now())
        self.assertEqual(tolov.qabul_qilgan, self.user)
        self.assertIsNone(tolov.bekor_qilingan)

    def test_ulush_ledgerga_yoziladi(self):
        tolov = self.accept()
        row = MaoshOperatsiyasi.objects.get()
        self.assertEqual(row.turi, Turi.HISOBLANGAN)
        self.assertEqual(row.summa, 120000)  # 300 000 × 40%
        self.assertEqual(row.oqituvchi, self.oqituvchi)
        self.assertEqual(row.tolov, tolov)
        self.assertEqual(row.davr, DEC)
        self.assertEqual(balans(self.oqituvchi), 120000)

    def test_sana_berilsa_oyning_birinchi_kuniga_keltiriladi(self):
        tolov = self.accept(davr=date(2026, 12, 17))
        self.assertEqual(Tolov.objects.get(pk=tolov.pk).davr, DEC)

    def test_audit_yoziladi(self):
        tolov = self.accept()
        audit = AuditJurnali.objects.get()
        self.assertEqual(audit.amal, AuditJurnali.Amal.TOLOV_QABUL)
        self.assertEqual(audit.foydalanuvchi, self.user)
        self.assertEqual((audit.obyekt_turi, audit.obyekt_id), ("tolov", tolov.pk))
        self.assertEqual(audit.tafsilot["summa"], "300000")
        self.assertEqual(audit.tafsilot["ulush"], "120000")
        self.assertEqual(audit.vaqt, self.clock.now())

    def test_foiz_nol_bo_lsa_ledger_yozilmaydi(self):
        yozilish = make_yozilish(make_guruh("Nol", oqituvchi=make_teacher("Nolinchi", "0")))
        self.accept(yozilish=yozilish)
        self.assertEqual(MaoshOperatsiyasi.objects.count(), 0)
        self.assertEqual(Tolov.objects.count(), 1)

    def test_yaxlitlash_half_up(self):
        teacher = make_teacher("Kasr", "33.33")
        yozilish = make_yozilish(make_guruh("Kasr-1", oqituvchi=teacher))
        self.accept(summa=12345, yozilish=yozilish)
        self.assertEqual(MaoshOperatsiyasi.objects.get().summa, 4115)

    def test_qisman_tolov_qabul_qilinadi(self):
        self.accept(summa=100000)
        self.assertEqual(balans(self.oqituvchi), 40000)


class ValidationTests(PaymentTestBase):
    def assert_nothing_saved(self):
        self.assertEqual(Tolov.objects.count(), 0)
        self.assertEqual(MaoshOperatsiyasi.objects.count(), 0)
        self.assertEqual(AuditJurnali.objects.count(), 0)

    def test_nol_va_manfiy_summa_rad_etiladi(self):
        for summa in (0, -1, Decimal("-250000"), "0", "-5"):
            with self.subTest(summa=summa), self.assertRaises(InvalidAmount):
                self.accept(summa=summa)
        self.assert_nothing_saved()

    def test_son_emas_va_kasr_rad_etiladi(self):
        for summa in (None, "", "abc", "12.5", float("nan")):
            with self.subTest(summa=summa), self.assertRaises(InvalidAmount):
                self.accept(summa=summa)
        self.assert_nothing_saved()

    def test_noto_g_ri_davr_rad_etiladi(self):
        with self.assertRaises(DomainError):
            self.accept(davr="2026-12")
        self.assert_nothing_saved()

    def test_uzun_izoh_rad_etiladi(self):
        with self.assertRaises(DomainError):
            self.accept(izoh="x" * 300)
        self.assert_nothing_saved()

    def test_tugagan_yozilish_rad_etiladi(self):
        """Guruhdan chiqarilgan (boshqa guruh/guruhda emas) o'quvchidan to'lov olinmaydi."""
        YozilishService().finish(self.yozilish)
        self.yozilish.refresh_from_db()
        with self.assertRaises(InvalidPayment):
            self.accept()
        self.assert_nothing_saved()

    def test_toxtatilgan_yozilish_rad_etiladi(self):
        YozilishService().pause(self.yozilish)
        self.yozilish.refresh_from_db()
        with self.assertRaises(InvalidPayment):
            self.accept()
        self.assert_nothing_saved()

    def test_boshqa_guruh_yozilishi_boshqa_oqituvchiga_yoziladi(self):
        """To'lov o'qituvchisi — AYNAN shu yozilish guruhining o'qituvchisi (BIZ-05)."""
        boshqa = make_guruh("Boshqa", oqituvchi=make_teacher("Boshqa ustoz", "10"))
        y2 = make_yozilish(boshqa, oquvchi=make_oquvchi("Vali", "Aliyev"))
        self.accept(yozilish=y2, summa=200000)
        self.assertEqual(balans(boshqa.oqituvchi), 20000)
        self.assertEqual(balans(self.oqituvchi), 0)


class DuplicateTests(PaymentTestBase):
    def test_takroriy_tolov_rad_etiladi(self):
        self.accept()
        with self.assertRaises(DuplicatePayment) as ctx:
            self.accept(summa=250000)
        self.assertIn("Dekabr 2026", str(ctx.exception))
        self.assertEqual(Tolov.objects.count(), 1)
        self.assertEqual(MaoshOperatsiyasi.objects.count(), 1)
        self.assertEqual(balans(self.oqituvchi), 120000)  # ikkinchi ulush qo'shilmadi

    def test_boshqa_oyga_tolov_mumkin(self):
        self.accept()
        self.accept(davr=Period(2026, 11))
        self.assertEqual(balans(self.oqituvchi), 240000)

    def test_poyga_holati_bazadagi_cheklov_ushlaydi(self):
        """Ikki kassir bir vaqtda: oldindan tekshiruv "yo'q" desa ham, UNIQUE cheklov
        ikkinchisini `DuplicatePayment` ga aylantiradi, ledger'ga hech narsa yozilmaydi."""

        class StaleRepo(TolovRepository):
            def exists_active(self, yozilish, davr):
                return False  # eskirgan o'qish: boshqa so'rov hali commit qilmagan

        service = PaymentService(tolovlar=StaleRepo(), clock=self.clock)
        self.accept()
        with self.assertRaises(DuplicatePayment):
            service.accept(yozilish=self.yozilish, davr=DAVR, summa=300000, qabul_qilgan=self.user)
        self.assertEqual(Tolov.objects.count(), 1)
        self.assertEqual(MaoshOperatsiyasi.objects.count(), 1)
        self.assertEqual(AuditJurnali.objects.count(), 1)
        self.assertEqual(balans(self.oqituvchi), 120000)


class CancelTests(PaymentTestBase):
    def test_bekor_qilish_balansni_tiklaydi(self):
        tolov = self.accept()
        self.cancel(tolov)
        self.assertEqual(balans(self.oqituvchi), 0)
        self.assertEqual(ledger_sum(self.oqituvchi), 0)

    def test_tolov_ochirilmaydi_belgilanadi(self):
        tolov = self.accept()
        self.cancel(tolov, sabab="Noto'g'ri o'quvchi")
        saved = Tolov.objects.get(pk=tolov.pk)
        self.assertEqual(saved.bekor_qilingan, self.clock.now())
        self.assertEqual(saved.bekor_qilgan, self.admin)
        self.assertEqual(saved.bekor_sababi, "Noto'g'ri o'quvchi")
        self.assertTrue(saved.is_cancelled)

    def test_chaqiruvchining_nusxasi_ham_yangilanadi(self):
        tolov = self.accept()
        self.cancel(tolov)
        self.assertTrue(tolov.is_cancelled)

    def test_jurnalda_storno_yozuvi_qoladi(self):
        tolov = self.accept()
        self.cancel(tolov, sabab="Xato")
        turlar = list(
            MaoshOperatsiyasi.objects.filter(tolov=tolov)
            .order_by("pk")
            .values_list("turi", "summa")
        )
        self.assertEqual(turlar, [(Turi.HISOBLANGAN, 120000), (Turi.STORNO, -120000)])
        self.assertIn("Xato", MaoshOperatsiyasi.objects.get(turi=Turi.STORNO).izoh)

    def test_sabab_majburiy(self):
        tolov = self.accept()
        for sabab in ("", "   ", None):
            with self.subTest(sabab=sabab), self.assertRaises(DomainError):
                self.cancel(tolov, sabab=sabab)
        self.assertFalse(Tolov.objects.get(pk=tolov.pk).is_cancelled)
        self.assertEqual(balans(self.oqituvchi), 120000)

    def test_ikkinchi_marta_bekor_qilib_bo_lmaydi(self):
        tolov = self.accept()
        self.cancel(tolov)
        with self.assertRaises(AlreadyCancelled):
            self.cancel(tolov)
        # eskirgan nusxa bilan ham: bazadagi holat qaror qiladi, ikkinchi storno yozilmaydi
        stale = SimpleNamespace(pk=tolov.pk)
        with self.assertRaises(AlreadyCancelled):
            self.cancel(stale)
        self.assertEqual(MaoshOperatsiyasi.objects.filter(turi=Turi.STORNO).count(), 1)
        self.assertEqual(balans(self.oqituvchi), 0)

    def test_bekor_qilingan_oyga_qayta_tolash_mumkin(self):
        tolov = self.accept()
        self.cancel(tolov)
        again = self.accept(summa=300000)
        self.assertNotEqual(again.pk, tolov.pk)
        self.assertEqual(balans(self.oqituvchi), 120000)

    def test_mavjud_bo_lmagan_tolov(self):
        with self.assertRaises(DomainError):
            self.cancel(SimpleNamespace(pk=999999))

    def test_audit_yoziladi(self):
        tolov = self.accept()
        self.cancel(tolov, sabab="Xato")
        audit = AuditJurnali.objects.get(amal=AuditJurnali.Amal.TOLOV_BEKOR)
        self.assertEqual(audit.foydalanuvchi, self.admin)
        self.assertEqual(audit.obyekt_id, tolov.pk)
        self.assertEqual(audit.tafsilot["sabab"], "Xato")
        self.assertEqual(audit.tafsilot["storno"], "-120000")

    def test_ulush_nol_bo_lsa_storno_ham_yozilmaydi(self):
        yozilish = make_yozilish(make_guruh("Nol", oqituvchi=make_teacher("Nolinchi", "0")))
        tolov = self.accept(yozilish=yozilish)
        self.cancel(tolov)
        self.assertEqual(MaoshOperatsiyasi.objects.count(), 0)

    def test_guruh_oqituvchisi_almashgan_bo_lsa_asl_oqituvchiga_qaytadi(self):
        tolov = self.accept()
        yangi = make_teacher("Yangi ustoz", "50")
        Guruh.objects.filter(pk=self.guruh.pk).update(oqituvchi=yangi)
        self.cancel(tolov)
        self.assertEqual(balans(self.oqituvchi), 0)
        self.assertEqual(balans(yangi), 0)
        storno = MaoshOperatsiyasi.objects.get(turi=Turi.STORNO)
        self.assertEqual(storno.oqituvchi, self.oqituvchi)

    def test_maosh_to_langandan_keyin_bekor_qilinsa_balans_manfiy(self):
        tolov = self.accept()
        payout_service(self.clock).pay(
            oqituvchi=self.oqituvchi, summa=100000, davr=DAVR, tolagan=self.user
        )
        self.cancel(tolov)
        self.assertEqual(balans(self.oqituvchi), -100000)  # 120 000 − 100 000 − 120 000
        self.assertEqual(balans(self.oqituvchi), ledger_sum(self.oqituvchi))


class EditTests(PaymentTestBase):
    """Tahrir = bekor qilish + yangi to'lov: ulush ikki marta hisoblanmaydi (BIZ-01)."""

    def test_tahrir_balansni_ikki_marta_hisoblamaydi(self):
        tolov = self.accept(summa=300000)
        self.assertEqual(balans(self.oqituvchi), 120000)
        self.cancel(tolov, sabab="Summa xato kiritilgan")
        self.accept(summa=200000)
        self.assertEqual(balans(self.oqituvchi), 80000)  # faqat yangi summaning 40% i
        self.assertEqual(balans(self.oqituvchi), ledger_sum(self.oqituvchi))

    def test_koplab_tahrirdan_keyin_ham_balans_toggri(self):
        tolov = self.accept(summa=300000)
        for summa in (250000, 100000, 300000):
            self.cancel(tolov)
            tolov = self.accept(summa=summa)
        self.assertEqual(balans(self.oqituvchi), 120000)
        self.assertEqual(Tolov.objects.filter(bekor_qilingan__isnull=True).count(), 1)

    def test_model_saqlash_balansga_tegmaydi(self):
        """Eski xato (BIZ-01): `save()` har safar ulush qo'shardi. Endi — yo'q."""
        tolov = Tolov.objects.get(pk=self.accept().pk)
        for _ in range(3):
            tolov.save()
        self.assertEqual(balans(self.oqituvchi), 120000)
