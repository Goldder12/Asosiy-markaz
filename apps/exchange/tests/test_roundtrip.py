"""Qabul mezoni 1: o'zi eksport qilgan fayl qayta import qilinadi (BUG-04) — XLSX va CSV."""

from decimal import Decimal

from django.test import TestCase

from apps.billing.tests.factories import make_teacher
from apps.courses.models import Guruh
from apps.courses.services import YozilishService
from apps.courses.tests.factories import make_fan, make_guruh, make_oquvchi, make_yozilish
from apps.students.models import Oquvchi
from apps.teachers.models import Oqituvchi

from .helpers import export_bytes, run_import


class RoundTripTests(TestCase):
    def setUp(self):
        self.ustoz = make_teacher("Dilshod Rahimov", "40")
        self.fan = make_fan("Matematika")
        self.guruh = make_guruh("Mat-1", fan=self.fan, oqituvchi=self.ustoz, narx=Decimal("300000"))
        self.oquvchi = Oquvchi.objects.create(
            ism="Ali", familiya="Valiyev", maktab="5-maktab", telefon="+998901112233",
            manzil="Toshkent, Chilonzor", ota_onasi="Karim", ota_ona_telefon="+998907778899",
        )  # fmt: skip
        make_yozilish(self.guruh, self.oquvchi)

    def snapshot(self):
        return (
            list(Oquvchi.objects.order_by("pk").values()),
            list(Oqituvchi.objects.order_by("pk").values()),
            list(Guruh.objects.order_by("pk").values()),
        )

    def test_hammasi_ikkala_formatda_ozgarishsiz_qaytadi(self):
        for nom in ("oquvchi", "oqituvchi", "guruh"):
            for fmt in ("xlsx", "csv"):
                with self.subTest(nom=nom, fmt=fmt):
                    before = self.snapshot()
                    data, filename = export_bytes(nom, fmt)
                    report = run_import(nom, data, filename)
                    self.assertTrue(report.ok, report.errors)
                    self.assertEqual((report.created, report.updated), (0, 0))
                    self.assertEqual(report.unchanged, 1)
                    self.assertEqual(report.warnings, [])  # faqat o'qiladigan ustunlar jim
                    self.assertEqual(self.snapshot(), before)

    def test_bosh_bazaga_import_qayta_tiklaydi(self):
        data = {nom: export_bytes(nom, "xlsx") for nom in ("oquvchi", "oqituvchi", "guruh")}
        before = self.snapshot()
        self.guruh.yozilishlar.all().delete()
        Guruh.objects.all().delete()
        Oquvchi.objects.all().delete()
        Oqituvchi.objects.all().delete()

        for nom in ("oqituvchi", "oquvchi"):  # guruh o'qituvchi va fanni talab qiladi
            self.assertTrue(run_import(nom, *data[nom]).ok)
        report = run_import("guruh", *data["guruh"])
        self.assertTrue(report.ok, report.errors)
        self.assertEqual(report.created, 1)

        restored = Guruh.objects.get(nomi="Mat-1")
        self.assertEqual(
            (restored.fan, restored.narx, restored.oqituvchi.ism),
            (self.fan, Decimal("300000"), "Dilshod Rahimov"),
        )
        for old, new in zip(before[0], list(Oquvchi.objects.values()), strict=True):
            for field in ("ism", "familiya", "telefon", "maktab", "manzil", "ota_onasi", "holat"):
                self.assertEqual(old[field], new[field])

    def test_guruh_importi_yozilishlarga_tegmaydi(self):
        data, filename = export_bytes("guruh", "csv")
        run_import("guruh", data, filename)
        self.assertEqual(self.guruh.yozilishlar.count(), 1)  # BIZ-07: hech kim jimgina yo'qolmaydi

    def test_arxivdagilar_va_maxsus_belgilar(self):
        Oquvchi.objects.create(
            ism="Vali", familiya="-1-uy", maktab="1", telefon="+998900000001", holat="arxiv"
        )
        make_oquvchi("O'ktam", "Ergashev")
        before = self.snapshot()
        data, filename = export_bytes("oquvchi", "csv")
        self.assertIn(b"'-1-uy", data)  # eksportda formula belgisi bilan boshlangan matn belgilandi
        report = run_import("oquvchi", data, filename)
        self.assertTrue(report.ok, report.errors)
        self.assertEqual(self.snapshot(), before)

    def test_yozilish_xizmati_import_bilan_buzilmaydi(self):
        YozilishService().pause(self.guruh.yozilishlar.get())
        data, filename = export_bytes("guruh", "xlsx")
        self.assertTrue(run_import("guruh", data, filename).ok)
