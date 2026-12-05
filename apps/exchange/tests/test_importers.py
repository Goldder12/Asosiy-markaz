"""Import: dry-run, yarim holda qolmaslik, xato hisoboti, BIZ-03, BUG-05, SEC-08."""

from contextlib import nullcontext
from datetime import date
from decimal import Decimal

from django.test import TestCase

from apps.billing.models import MaoshOperatsiyasi
from apps.billing.tests.factories import make_teacher, payment_service
from apps.core.testing import make_user
from apps.courses.tests.factories import make_fan, make_guruh, make_oqituvchi, make_yozilish
from apps.exchange import registry
from apps.exchange.importers.base import BaseImporter
from apps.exchange.importers.oquvchi import OquvchiImporter
from apps.exchange.reading import Table, TableRow
from apps.students.models import Oquvchi
from apps.teachers.models import Oqituvchi

from .helpers import csv_bytes, run_import

HEAD = "Ism,Familiya,Telefon,Maktab,Manzil,Ota-onasi,Ota-ona telefoni,Holat"


class OquvchiImportTests(TestCase):
    def test_yaratadi_va_yangilaydi(self):
        Oquvchi.objects.create(
            ism="Ali", familiya="Valiyev", maktab="Eski", telefon="+998901112233"
        )
        data = csv_bytes(
            HEAD,
            "Ali,Valiyev,90 111 22 33,Yangi maktab,,,,",
            "Vali,Karimov,+998 90 555 66 77,7-maktab,Toshkent,Karim,,Arxivda",
        )
        report = run_import("oquvchi", data, "a.csv")
        self.assertTrue(report.ok, report.errors)
        self.assertEqual((report.created, report.updated, report.unchanged), (1, 1, 0))
        self.assertEqual(Oquvchi.objects.get(ism="Ali").maktab, "Yangi maktab")
        vali = Oquvchi.objects.get(ism="Vali")
        self.assertEqual(
            (vali.telefon, vali.holat, vali.ota_ona_telefon), ("+998905556677", "arxiv", None)
        )

    def test_dry_run_hech_narsa_yozmaydi(self):
        data = csv_bytes(HEAD, "Vali,Karimov,+998905556677,7-maktab,,,,")
        report = run_import("oquvchi", data, "a.csv", dry_run=True)
        self.assertTrue(report.ok)
        self.assertEqual((report.created, report.committed), (1, False))
        self.assertEqual(Oquvchi.objects.count(), 0)

    def test_xato_bor_bolsa_hech_narsa_yozilmaydi(self):
        data = csv_bytes(
            HEAD,
            "Vali,Karimov,+998905556677,7-maktab,,,,",  # yaxshi qator
            "Sher,,+998905556678,7-maktab,,,,",  # familiya yo'q
            "Gul,Aliyeva,12345,7-maktab,,,,",  # telefon noto'g'ri
            "Nur,=cmd|x,+998905556679,7-maktab,,,,",  # formula
        )
        report = run_import("oquvchi", data, "a.csv")
        self.assertFalse(report.ok)
        self.assertFalse(report.committed)
        self.assertEqual(Oquvchi.objects.count(), 0)  # yarim holda qolmadi
        self.assertEqual([e.row for e in report.errors], [3, 4, 5])  # fayldagi qator raqamlari
        self.assertIn("Familiya", report.errors[0].message)
        self.assertIn("telefon", report.errors[1].message)
        self.assertIn("formula", report.errors[2].message)

    def test_fayl_ichida_takror(self):
        data = csv_bytes(HEAD, "Ali,Valiyev,+998901112233,5,,,,", "ali,VALIYEV,+998901112233,6,,,,")
        report = run_import("oquvchi", data, "a.csv")
        self.assertEqual([(e.row, "takror" in e.message) for e in report.errors], [(3, True)])

    def test_majburiy_ustun_yoq(self):
        report = run_import("oquvchi", csv_bytes("Ism,Familiya", "Ali,Valiyev"), "a.csv")
        self.assertFalse(report.ok)
        self.assertIn("Telefon", report.errors[0].message)

    def test_bosh_katak_nan_matni_yozilmaydi(self):  # BUG-05
        data = csv_bytes(HEAD, "Ali,Valiyev,+998901112233,5-maktab,,,,")
        run_import("oquvchi", data, "a.csv")
        o = Oquvchi.objects.get()
        self.assertEqual((o.manzil, o.ota_onasi, o.ota_ona_telefon), ("", None, None))

    def test_eski_shablon_ustunlari_ogohlantiradi_balansga_tegmaydi(self):  # BIZ-03
        data = csv_bytes("id,ism,tel,maosh,foiz", "1,Dilshod,+998901234567,5000000,40")
        report = run_import("oqituvchi", data, "a.csv")
        self.assertTrue(report.ok, report.errors)
        self.assertTrue(any("maosh" in w for w in report.warnings))
        teacher = Oqituvchi.objects.get()
        self.assertEqual((teacher.foiz, teacher.balans), (Decimal("40.00"), Decimal(0)))
        self.assertEqual(MaoshOperatsiyasi.objects.count(), 0)


class OqituvchiImportTests(TestCase):
    def test_import_mavjud_oqituvchi_balansini_ozgartirmaydi(self):
        guruh = make_guruh(oqituvchi=make_teacher("Foizli", "40"))
        payment_service().accept(
            yozilish=make_yozilish(guruh), davr=date(2026, 12, 1), summa=300000,
            qabul_qilgan=make_user("k", "kassir"),
        )  # fmt: skip
        before = guruh.oqituvchi.balans
        self.assertGreater(before, 0)
        data = csv_bytes("Ism,Telefon,Foiz,Holat", "Foizli,+998901234567,50,Faol")
        self.assertTrue(run_import("oqituvchi", data, "a.csv").ok)
        teacher = Oqituvchi.objects.get(ism="Foizli")
        self.assertEqual(teacher.foiz, Decimal("50.00"))
        self.assertEqual(teacher.balans, before)

    def test_foiz_100_dan_oshsa_xato(self):
        data = csv_bytes("Ism,Telefon,Foiz", "A,+998901234567,101")
        report = run_import("oqituvchi", data, "a.csv")
        self.assertIn("0 dan 100", report.errors[0].message)


class GuruhImportTests(TestCase):
    HEAD = "Nomi,Fan,O'qituvchi,Daraja,Narx,Kutish ro'yxatida,Holat"

    def setUp(self):
        self.fan = make_fan("Matematika")
        self.ustoz = make_oqituvchi("Dilshod")

    def test_yaratadi(self):
        report = run_import(
            "guruh", csv_bytes(self.HEAD, "Mat-1,matematika,dilshod,O'rta,300 000,Ha,"), "a.csv"
        )
        self.assertTrue(report.ok, report.errors)
        self.assertEqual(report.created, 1)
        g = self.fan.guruhlar.get()
        self.assertEqual(
            (g.daraja, g.narx, g.kutish, g.faol), ("orta", Decimal(300000), True, True)
        )

    def test_fan_va_oqituvchi_jimgina_yaratilmaydi(self):
        data = csv_bytes(self.HEAD, "A,Fizika,Dilshod,Katta,1,,", "B,Matematika,Noma'lum,Katta,1,,")
        report = run_import("guruh", data, "a.csv")
        self.assertEqual([e.row for e in report.errors], [2, 3])
        self.assertIn("Fizika", report.errors[0].message)
        self.assertIn("Noma'lum", report.errors[1].message)
        self.assertEqual(self.fan.guruhlar.count(), 0)

    def test_oquvchisi_bor_guruhni_arxivlab_bolmaydi(self):
        guruh = make_guruh("Mat-1", fan=self.fan, oqituvchi=self.ustoz)
        make_yozilish(guruh)
        report = run_import(
            "guruh",
            csv_bytes(self.HEAD, "Mat-1,Matematika,Dilshod,Katta,300000,Yo'q,Arxivda"),
            "a.csv",
        )
        self.assertFalse(report.ok)
        self.assertIn("o'quvchilar bor", report.errors[0].message)
        guruh.refresh_from_db()
        self.assertTrue(guruh.faol)

    def test_arxivdagi_oqituvchi_tayinlanmaydi(self):
        make_oqituvchi("Arxivchi", faol=False)
        report = run_import(
            "guruh", csv_bytes(self.HEAD, "X,Matematika,Arxivchi,Katta,1,Yo'q,"), "a.csv"
        )
        self.assertIn("arxivda", report.errors[0].message)

    def test_noto_gri_daraja_va_narx(self):
        data = csv_bytes(
            self.HEAD,
            "A,Matematika,Dilshod,Zo'r,1,,",
            "B,Matematika,Dilshod,Katta,-5,,",
            "C,Matematika,Dilshod,Katta,1.5,,",
        )
        report = run_import("guruh", data, "a.csv")
        self.assertEqual([e.row for e in report.errors], [2, 3, 4])


class FakeRepo:
    """DIP: importer DB'siz soxta repository bilan ham ishlaydi."""

    def __init__(self, existing=()):
        self.existing, self.created, self.updated = list(existing), [], []

    def atomic(self):
        return nullcontext()

    def all(self):
        return self.existing

    def bulk_create(self, objs):
        self.created += list(objs)

    def bulk_update(self, objs, fields):
        self.updated += list(objs)


class FakeRepositoryTests(TestCase):
    def test_importer_repository_ni_konstruktordan_oladi(self):
        table = Table(
            headers=("Ism", "Familiya", "Telefon", "Maktab"),
            rows=(TableRow(2, ("Ali", "Valiyev", "+998901112233", "5")),),
        )
        repo = FakeRepo()
        report = OquvchiImporter(repository=repo).run(table, dry_run=False)
        self.assertTrue(report.ok)
        self.assertEqual([o.ism for o in repo.created], ["Ali"])

    def test_barcha_importerlar_bir_xil_kontraktda(self):
        for _, cls in registry.importers.items():
            self.assertTrue(issubclass(cls, BaseImporter))
            self.assertTrue(cls.template_filename.endswith(".xlsx"))
