from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.teachers.forms import OqituvchiForm
from apps.teachers.models import Oqituvchi


def create(foiz):
    return Oqituvchi.objects.create(ism="Dilshod", telefon="+998901234567", foiz=foiz)


class OqituvchiModelTests(TestCase):
    def test_maosh_maydoni_yoq(self):
        self.assertNotIn("maosh", {f.name for f in Oqituvchi._meta.get_fields()})

    def test_baza_foiz_chegarasini_o_zi_rad_etadi(self):
        # Validator aylanib o'tilsa ham (to'g'ridan-to'g'ri create) CHECK ishlaydi.
        for bad in (Decimal("100.01"), Decimal("-0.01"), Decimal("150")):
            with self.subTest(foiz=bad), self.assertRaises(IntegrityError), transaction.atomic():
                create(bad)
        self.assertEqual(Oqituvchi.objects.count(), 0)

    def test_chegara_qiymatlari_qabul_qilinadi(self):
        for good in (Decimal("0"), Decimal("100"), Decimal("33.33")):
            with self.subTest(foiz=good):
                create(good)
        self.assertEqual(Oqituvchi.objects.count(), 3)

    def test_standart_faol_va_balans_nol(self):
        o = create(Decimal("20"))
        self.assertTrue(o.faol)
        self.assertEqual(o.balans, 0)


class OqituvchiFormTests(TestCase):
    def data(self, **extra):
        data = {"ism": "Dilshod", "telefon": "90 123 45 67", "foiz": "40"}
        data.update(extra)
        return data

    def test_togri_forma(self):
        form = OqituvchiForm(self.data())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["telefon"], "+998901234567")
        self.assertEqual(form.cleaned_data["foiz"], Decimal("40"))

    def test_bosh_foiz_500_bermaydi_va_nol_bo_ladi(self):  # BUG-03
        for value in ("", "   "):
            with self.subTest(foiz=value):
                form = OqituvchiForm(self.data(foiz=value))
                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.cleaned_data["foiz"], Decimal(0))
        no_key = self.data()
        del no_key["foiz"]
        form = OqituvchiForm(no_key)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["foiz"], Decimal(0))

    def test_foiz_chegaradan_tashqarida_rad_etiladi(self):
        for bad in ("101", "-1", "100.01", "abc"):
            with self.subTest(foiz=bad):
                form = OqituvchiForm(self.data(foiz=bad))
                self.assertFalse(form.is_valid())
                self.assertIn("foiz", form.errors)

    def test_kasrli_foiz(self):
        form = OqituvchiForm(self.data(foiz="12.5"))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["foiz"], Decimal("12.5"))

    def test_yaroqsiz_telefon(self):
        form = OqituvchiForm(self.data(telefon="123"))
        self.assertFalse(form.is_valid())
        self.assertIn("telefon", form.errors)

    def test_formada_maosh_va_faol_yoq(self):  # BIZ-03
        self.assertEqual(list(OqituvchiForm().fields), ["ism", "telefon", "foiz"])

    def test_tahrirda_maosh_yuborilsa_e_tiborga_olinmaydi(self):
        o = create(Decimal("10"))
        form = OqituvchiForm(self.data(maosh="9999999"), instance=o)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertNotIn("maosh", form.cleaned_data)
