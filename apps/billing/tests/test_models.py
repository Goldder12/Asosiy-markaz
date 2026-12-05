from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.billing.models import AuditJurnali, Chiqim, MaoshOperatsiyasi, Tolov
from apps.core.exceptions import ImmutableRecordError
from apps.core.permissions import Role
from apps.core.testing import make_user

from .factories import DEC, NOV, balans, make_guruh, make_tolov, make_yozilish

Turi = MaoshOperatsiyasi.Turi


class TolovConstraintTests(TestCase):
    def setUp(self):
        self.user = make_user("kassir", Role.KASSIR)
        self.yozilish = make_yozilish(make_guruh())

    def test_summa_nol_yoki_manfiy_bazada_rad_etiladi(self):
        for summa in (0, -1, Decimal("-250000")):
            with self.subTest(summa=summa), self.assertRaises(IntegrityError):
                with transaction.atomic():
                    make_tolov(self.yozilish, self.user, summa=summa)

    def test_takroriy_amaldagi_tolov_bazada_imkonsiz(self):
        make_tolov(self.yozilish, self.user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_tolov(self.yozilish, self.user)

    def test_bekor_qilingandan_keyin_shu_oyga_qayta_tolash_mumkin(self):
        first = make_tolov(self.yozilish, self.user)
        Tolov.objects.filter(pk=first.pk).update(bekor_qilingan=timezone.now())
        second = make_tolov(self.yozilish, self.user)
        self.assertEqual(Tolov.objects.filter(yozilish=self.yozilish, davr=DEC).count(), 2)
        self.assertIsNone(second.bekor_qilingan)

    def test_boshqa_oy_yoki_boshqa_yozilish_cheklanmaydi(self):
        make_tolov(self.yozilish, self.user)
        make_tolov(self.yozilish, self.user, davr=NOV)
        make_tolov(make_yozilish(make_guruh("Mat-2")), self.user)
        self.assertEqual(Tolov.objects.count(), 3)

    def test_uuid_noyob_va_avtomatik(self):
        a = make_tolov(self.yozilish, self.user)
        b = make_tolov(self.yozilish, self.user, davr=NOV)
        self.assertNotEqual(a.uuid, b.uuid)

    def test_is_cancelled(self):
        tolov = make_tolov(self.yozilish, self.user)
        self.assertFalse(tolov.is_cancelled)
        tolov.bekor_qilingan = timezone.now()
        self.assertTrue(tolov.is_cancelled)

    def test_tolangan_vaqt_view_bermasa_hozirgi_vaqt(self):
        before = timezone.now() - timedelta(seconds=1)
        tolov = make_tolov(self.yozilish, self.user)
        self.assertGreaterEqual(tolov.tolangan_vaqt, before)  # BUG-14: auto_now_add ziddiyati yo'q
        custom = timezone.now() - timedelta(days=3)
        other = make_tolov(self.yozilish, self.user, davr=NOV, tolangan_vaqt=custom)
        self.assertEqual(other.tolangan_vaqt, custom)  # berilgan qiymat e'tiborga olinadi


class ChiqimConstraintTests(TestCase):
    def test_summa_musbat_bo_lishi_shart(self):
        user = make_user("admin", Role.ADMIN)
        oqituvchi = make_guruh().oqituvchi
        for summa in (0, -5):
            with self.subTest(summa=summa), self.assertRaises(IntegrityError):
                with transaction.atomic():
                    Chiqim.objects.create(oqituvchi=oqituvchi, summa=summa, davr=DEC, tolagan=user)
        Chiqim.objects.create(oqituvchi=oqituvchi, summa=1, davr=DEC, tolagan=user)


class LedgerConstraintTests(TestCase):
    def setUp(self):
        self.oqituvchi = make_guruh().oqituvchi

    def add(self, turi, summa):
        return MaoshOperatsiyasi.objects.create(
            oqituvchi=self.oqituvchi, turi=turi, summa=summa, davr=DEC
        )

    def test_nol_summa_rad_etiladi(self):
        for turi in Turi.values:
            with self.subTest(turi=turi), self.assertRaises(IntegrityError):
                with transaction.atomic():
                    self.add(turi, 0)

    def test_ishora_turga_mos_bo_lishi_shart(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.add(Turi.HISOBLANGAN, -100)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.add(Turi.TOLANGAN, 100)

    def test_storno_va_tuzatish_ikkala_ishorada(self):
        self.add(Turi.STORNO, -100)
        self.add(Turi.STORNO, 100)
        self.add(Turi.TUZATISH, -5)
        self.add(Turi.TUZATISH, 5)
        self.assertEqual(MaoshOperatsiyasi.objects.count(), 4)

    def test_balans_jurnal_yigindisi(self):
        self.add(Turi.HISOBLANGAN, 120000)
        self.add(Turi.TOLANGAN, -50000)
        self.add(Turi.STORNO, -20000)
        self.assertEqual(balans(self.oqituvchi), 50000)

    def test_balans_jurnal_bo_sh_bo_lsa_nol(self):
        self.assertEqual(balans(self.oqituvchi), Decimal(0))


class AppendOnlyTests(TestCase):
    """Jurnal yozuvi o'zgarmaydi va o'chirilmaydi — xato bo'lsa storno qo'shiladi."""

    def setUp(self):
        self.oqituvchi = make_guruh().oqituvchi
        self.row = MaoshOperatsiyasi.objects.create(
            oqituvchi=self.oqituvchi, turi=Turi.HISOBLANGAN, summa=100, davr=DEC
        )

    def test_qayta_saqlash_taqiqlanadi(self):
        self.row.summa = 999
        with self.assertRaises(ImmutableRecordError):
            self.row.save()
        self.assertEqual(MaoshOperatsiyasi.objects.get(pk=self.row.pk).summa, 100)

    def test_ochirish_taqiqlanadi(self):
        with self.assertRaises(ImmutableRecordError):
            self.row.delete()
        self.assertEqual(MaoshOperatsiyasi.objects.count(), 1)

    def test_ommaviy_update_va_delete_taqiqlanadi(self):
        with self.assertRaises(ImmutableRecordError):
            MaoshOperatsiyasi.objects.all().update(summa=1)
        with self.assertRaises(ImmutableRecordError):
            MaoshOperatsiyasi.objects.all().delete()
        self.assertEqual(MaoshOperatsiyasi.objects.get(pk=self.row.pk).summa, 100)

    def test_audit_ham_o_zgarmaydi(self):
        audit = AuditJurnali.objects.create(
            foydalanuvchi=make_user("u", Role.ADMIN),
            amal=AuditJurnali.Amal.TOLOV_QABUL,
            obyekt_turi="tolov",
            obyekt_id=1,
        )
        with self.assertRaises(ImmutableRecordError):
            audit.save()
        with self.assertRaises(ImmutableRecordError):
            audit.delete()


class SaveYonTaSirsizTests(TestCase):
    """Qabul mezoni 3: hech bir modelning save() boshqa model holatini o'zgartirmaydi."""

    def test_tolov_saqlash_ledger_yozmaydi(self):
        user = make_user("kassir", Role.KASSIR)
        tolov = make_tolov(make_yozilish(make_guruh()), user)
        tolov.izoh = "o'zgardi"
        tolov.save()
        tolov.save()
        self.assertEqual(MaoshOperatsiyasi.objects.count(), 0)

    def test_chiqim_saqlash_ledger_yozmaydi(self):
        user = make_user("admin", Role.ADMIN)
        chiqim = Chiqim.objects.create(
            oqituvchi=make_guruh().oqituvchi, summa=10, davr=DEC, tolagan=user
        )
        chiqim.izoh = "x"
        chiqim.save()
        self.assertEqual(MaoshOperatsiyasi.objects.count(), 0)
