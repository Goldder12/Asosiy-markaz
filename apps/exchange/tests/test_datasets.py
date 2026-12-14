"""Eksport datasetlari: ma'lumot, formula-injection (SEC-08), BUG-02/10, BIZ-14 regressiyalari."""

from datetime import UTC, date, datetime
from decimal import Decimal

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.billing.models import Tolov
from apps.billing.tests.factories import make_guruh, make_oquvchi, make_yozilish, payment_service
from apps.core.periods import Period
from apps.core.testing import FixedClock, make_user
from apps.exchange import registry
from apps.exchange.exporters.datasets import BugunDataset, OquvchiDataset, TolovDataset
from apps.exchange.exporters.xlsx import XLSX_CONTENT_TYPE
from apps.students.models import Oquvchi

from .helpers import export_table

NOW = datetime(2026, 12, 2, 7, 0, tzinfo=UTC)  # Toshkentda 12:00
DEFAULT_DAVR = Period(2026, 12)


class DatasetTests(TestCase):
    def setUp(self):
        self.kassir = make_user("kassir", "kassir")
        self.guruh = make_guruh("Mat-1", narx=Decimal("300000"))
        self.karimov = make_yozilish(self.guruh, make_oquvchi("Sardor", "Karimov"))
        self.aliyev = make_yozilish(self.guruh, make_oquvchi("Ali", "Aliyev"))

    def accept(self, yozilish, davr=DEFAULT_DAVR, summa=300000, clock=None):
        return payment_service(clock).accept(
            yozilish=yozilish, davr=davr, summa=summa, qabul_qilgan=self.kassir
        )

    def test_bugun_familiya_filtri_xato_bermaydi(self):  # BUG-02 regressiyasi (StatTolovView)
        self.accept(self.karimov)
        self.accept(self.aliyev)
        rows = list(BugunDataset(filters={"q": "karimov"}, clock=FixedClock()).rows())
        self.assertEqual([r[1] for r in rows], ["Karimov Sardor"])

    def test_bugun_toshkent_kuni_bilan(self):  # BIZ-14: UTC 23:30 = Toshkent ertasi 04:30
        late = FixedClock(datetime(2026, 12, 1, 23, 30, tzinfo=UTC))
        self.accept(self.karimov, clock=late)  # Toshkentda 2026-12-02 04:30
        self.assertEqual(len(list(BugunDataset(clock=FixedClock()).rows())), 1)

    def test_tolov_sana_oraligi_oxirgi_kunni_oladi(self):  # BUG-10
        self.accept(self.karimov)
        table = export_table("tolov", dan=date(2026, 12, 1), gacha=date(2026, 12, 2))
        self.assertEqual(len(table.rows), 1)
        self.assertEqual(table.rows[0].cells[table.headers.index("Davr")], "Dekabr 2026")
        self.assertEqual(table.rows[0].cells[table.headers.index("Holat")], "Amaldagi")

    def test_tolov_bekor_qilingani_holati_bilan(self):
        tolov = self.accept(self.karimov)
        payment_service().cancel(tolov, sabab="xato", bekor_qilgan=self.kassir)
        table = export_table("tolov")
        self.assertEqual(table.rows[0].cells[table.headers.index("Holat")], "Bekor qilingan")

    def test_tolov_eksporti_n_plus_1_siz(self):  # PERF-02
        for i in range(5):
            self.accept(make_yozilish(self.guruh, make_oquvchi(f"Ism{i}", f"Fam{i}")))
        with CaptureQueriesContext(connection) as ctx:
            rows = list(TolovDataset().rows())
        self.assertEqual(len(rows), 5)
        self.assertLessEqual(len(ctx), 2)

    def test_oquvchi_eksporti_formula_himoyasi_va_n_plus_1_siz(self):
        Oquvchi.objects.create(
            ism='=HYPERLINK("http://x")', familiya="Hack", maktab="1", telefon="+998900000009"
        )
        with CaptureQueriesContext(connection) as ctx:
            table = export_table("oquvchi")
            list(OquvchiDataset().rows())
        self.assertLessEqual(len(ctx), 6)
        names = [r.cells[0] for r in table.rows]
        self.assertIn('\'=HYPERLINK("http://x")', names)
        self.assertTrue(all(not n.startswith("=") for n in names))
        guruhlar = {r.cells[1]: r.cells[table.headers.index("Guruhlar")] for r in table.rows}
        self.assertEqual(guruhlar["Karimov"], "Mat-1")

    def test_statistika_va_maosh(self):
        self.accept(self.karimov)
        stat = export_table("statistika")
        self.assertEqual(stat.rows[0].cells[0], "Dekabr 2026")
        self.assertEqual(stat.rows[0].cells[2], "Mat-1")
        maosh = export_table("maosh")
        self.assertEqual(maosh.rows[0].cells[maosh.headers.index("Hisoblangan")], "120000")

    def test_ruxsatlar_dataset_klassida(self):
        roles = {nom: set(cls.allowed_roles) for nom, cls in registry.datasets.items()}
        for nom in ("tolov", "bugun", "statistika", "maosh"):
            self.assertNotIn("kuzatuvchi", roles[nom])
        self.assertNotIn("kuzatuvchi", roles["oquvchi"])
        self.assertEqual(roles["oqituvchi"], {"admin"})

    def test_xlsx_content_type(self):
        self.assertEqual(
            XLSX_CONTENT_TYPE, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        self.assertEqual(Tolov.objects.count(), 0)
