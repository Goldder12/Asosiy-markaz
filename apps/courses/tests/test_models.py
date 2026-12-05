from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from apps.courses.models import Fan, Guruh, Yozilish

from .factories import make_fan, make_guruh, make_oqituvchi, make_oquvchi, make_yozilish


class FanGuruhModelTests(TestCase):
    def test_fan_nomi_noyob(self):
        make_fan("Fizika")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Fan.objects.create(nomi="Fizika")

    def test_guruhda_fan_majburiy(self):  # BIZ-08
        with self.assertRaises(IntegrityError), transaction.atomic():
            Guruh.objects.create(
                nomi="G", oqituvchi=make_oqituvchi(), daraja="katta", narx=Decimal(1000)
            )

    def test_guruhda_oqituvchi_majburiy(self):  # BIZ-05
        with self.assertRaises(IntegrityError), transaction.atomic():
            Guruh.objects.create(nomi="G", fan=make_fan(), daraja="katta", narx=Decimal(1000))

    def test_guruh_nomi_noyob(self):
        make_guruh("A-1")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Guruh.objects.create(
                nomi="A-1",
                fan=make_fan("Boshqa"),
                oqituvchi=make_oqituvchi("Boshqa"),
                daraja="orta",
                narx=Decimal(1000),
            )

    def test_manfiy_narx_bazada_rad_etiladi(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_guruh("Manfiy", narx=Decimal("-1"))

    def test_guruhi_bor_fan_va_oqituvchi_ochirilmaydi(self):
        guruh = make_guruh()
        with self.assertRaises(ProtectedError):
            guruh.fan.delete()
        with self.assertRaises(ProtectedError):
            guruh.oqituvchi.delete()


class YozilishModelTests(TestCase):
    def setUp(self):
        self.guruh = make_guruh()
        self.oquvchi = make_oquvchi()

    def test_standart_qiymatlar(self):
        y = make_yozilish(self.guruh, self.oquvchi)
        self.assertEqual(y.holat, Yozilish.Holat.FAOL)
        self.assertEqual(y.chegirma, 0)
        self.assertIsNone(y.tugagan)
        self.assertIsNotNone(y.boshlangan)

    def test_takroriy_faol_yozilish_bazada_rad_etiladi(self):
        make_yozilish(self.guruh, self.oquvchi)
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_yozilish(self.guruh, self.oquvchi)

    def test_tugagandan_keyin_qayta_yozilish_mumkin(self):
        make_yozilish(
            self.guruh,
            self.oquvchi,
            holat=Yozilish.Holat.TUGAGAN,
            tugagan=date.today(),
        )
        make_yozilish(self.guruh, self.oquvchi)
        self.assertEqual(Yozilish.objects.filter(oquvchi=self.oquvchi).count(), 2)

    def test_chegirma_0_100_bazada(self):
        for bad in (Decimal("-1"), Decimal("101")):
            oquvchi = make_oquvchi(familiya=f"F{bad}")
            with self.subTest(chegirma=bad), self.assertRaises(IntegrityError):
                with transaction.atomic():
                    make_yozilish(self.guruh, oquvchi, chegirma=bad)

    def test_tugash_sanasi_boshlanishdan_oldin_bolmaydi(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_yozilish(
                self.guruh,
                self.oquvchi,
                boshlangan=date(2026, 5, 10),
                tugagan=date(2026, 5, 9),
                holat=Yozilish.Holat.TUGAGAN,
            )

    def test_oquvchi_va_guruh_ochirilmaydi_yozilish_bor(self):
        make_yozilish(self.guruh, self.oquvchi)
        with self.assertRaises(ProtectedError):
            self.oquvchi.delete()
        with self.assertRaises(ProtectedError):
            self.guruh.delete()

    def test_chegirmali_narx(self):
        y = make_yozilish(self.guruh, self.oquvchi, chegirma=Decimal("10"))
        y.refresh_from_db()
        self.assertEqual(y.chegirmali_narx, Decimal("270000"))
        y.chegirma = Decimal("33.33")
        y.guruh.narx = Decimal("100000")
        self.assertEqual(y.chegirmali_narx, Decimal("66670"))
