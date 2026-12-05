from decimal import Decimal

from django.test import TestCase

from apps.courses.forms import ChegirmaForm, FanForm, GuruhForm

from .factories import make_fan, make_guruh, make_oqituvchi


def guruh_data(fan, oqituvchi, **extra):
    data = {
        "nomi": "Ingliz-1",
        "fan": fan.pk if fan else "",
        "oqituvchi": oqituvchi.pk if oqituvchi else "",
        "daraja": "orta",
        "narx": "250000",
    }
    data.update(extra)
    return data


class GuruhFormTests(TestCase):
    def setUp(self):
        self.fan = make_fan("Ingliz tili")
        self.oqituvchi = make_oqituvchi("Dilshod")

    def test_togri_malumot(self):
        form = GuruhForm(guruh_data(self.fan, self.oqituvchi))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["narx"], Decimal("250000"))

    def test_fan_majburiy(self):
        form = GuruhForm(guruh_data(None, self.oqituvchi))
        self.assertFalse(form.is_valid())
        self.assertIn("fan", form.errors)

    def test_oqituvchi_majburiy(self):
        form = GuruhForm(guruh_data(self.fan, None))
        self.assertFalse(form.is_valid())
        self.assertIn("oqituvchi", form.errors)

    def test_manfiy_narx_rad_etiladi(self):
        form = GuruhForm(guruh_data(self.fan, self.oqituvchi, narx="-5"))
        self.assertFalse(form.is_valid())
        self.assertIn("narx", form.errors)

    def test_arxivdagi_oqituvchi_tanlanmaydi(self):
        arxiv = make_oqituvchi("Arxivdagi", faol=False)
        form = GuruhForm(guruh_data(self.fan, arxiv))
        self.assertFalse(form.is_valid())
        self.assertIn("oqituvchi", form.errors)

    def test_hozirgi_oqituvchi_arxivda_bolsa_ham_qoladi(self):
        guruh = make_guruh("Eski", oqituvchi=make_oqituvchi("Ketgan"))
        guruh.oqituvchi.faol = False
        guruh.oqituvchi.save()
        form = GuruhForm(instance=guruh)
        self.assertIn(guruh.oqituvchi, form.fields["oqituvchi"].queryset)


class FanFormTests(TestCase):
    def test_nom_majburiy(self):
        self.assertFalse(FanForm({"nomi": ""}).is_valid())

    def test_takroriy_nom_rad_etiladi(self):
        make_fan("Kimyo")
        form = FanForm({"nomi": "Kimyo"})
        self.assertFalse(form.is_valid())
        self.assertIn("nomi", form.errors)


class ChegirmaFormTests(TestCase):
    def test_chegirma_chegarasi(self):
        cases = (("0", True), ("100", True), ("12.5", True), ("101", False), ("-1", False))
        for value, ok in cases:
            with self.subTest(value=value):
                self.assertEqual(ChegirmaForm({"chegirma": value}).is_valid(), ok)
