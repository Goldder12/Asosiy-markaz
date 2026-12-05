from django.test import TestCase

from apps.students.forms import OquvchiForm
from apps.students.models import Oquvchi


def form_data(**extra):
    data = {
        "ism": "Ali",
        "familiya": "Valiyev",
        "maktab": "5-maktab",
        "manzil": "",
        "telefon": "90 123-45-67",
        "ota_onasi": "",
        "ota_ona_telefon": "",
    }
    data.update(extra)
    return data


class OquvchiModelTests(TestCase):
    def test_oylik_tulov_maydoni_yoq(self):
        names = {f.name for f in Oquvchi._meta.get_fields()}
        self.assertNotIn("oylik_tulov", names)

    def test_standart_holat_faol(self):
        o = Oquvchi.objects.create(
            ism="A", familiya="B", maktab="1", telefon="+998901234567"
        )
        self.assertEqual(o.holat, Oquvchi.Holat.FAOL)
        self.assertFalse(o.is_archived)
        self.assertEqual(str(o), "B A")


class OquvchiFormTests(TestCase):
    def test_telefon_normallashtiriladi(self):
        form = OquvchiForm(form_data(telefon="+998 90 123-45-67"))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["telefon"], "+998901234567")

    def test_toq_9_xonali_telefon(self):
        form = OquvchiForm(form_data(telefon="901234567"))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["telefon"], "+998901234567")

    def test_yaroqsiz_telefon_rad_etiladi(self):
        for bad in ("abc", "12345", "+1 202 555 0100"):
            with self.subTest(telefon=bad):
                form = OquvchiForm(form_data(telefon=bad))
                self.assertFalse(form.is_valid())
                self.assertIn("telefon", form.errors)

    def test_ota_ona_maydonlari_ixtiyoriy(self):
        form = OquvchiForm(form_data())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertIsNone(form.cleaned_data["ota_onasi"])
        self.assertIsNone(form.cleaned_data["ota_ona_telefon"])

    def test_ota_ona_telefoni_normallashtiriladi_va_tekshiriladi(self):
        ok = OquvchiForm(form_data(ota_ona_telefon="93 111 22 33"))
        self.assertTrue(ok.is_valid(), ok.errors)
        self.assertEqual(ok.cleaned_data["ota_ona_telefon"], "+998931112233")
        bad = OquvchiForm(form_data(ota_ona_telefon="xato"))
        self.assertFalse(bad.is_valid())
        self.assertIn("ota_ona_telefon", bad.errors)

    def test_majburiy_maydonlar(self):
        form = OquvchiForm({})
        self.assertFalse(form.is_valid())
        for name in ("ism", "familiya", "maktab", "telefon"):
            self.assertIn(name, form.errors)

    def test_formada_oylik_tulov_va_holat_yoq(self):
        self.assertNotIn("oylik_tulov", OquvchiForm().fields)
        self.assertNotIn("holat", OquvchiForm().fields)
