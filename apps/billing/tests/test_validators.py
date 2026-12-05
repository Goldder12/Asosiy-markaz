from datetime import date, datetime
from decimal import Decimal

from django.test import SimpleTestCase

from apps.billing.exceptions import InvalidAmount
from apps.billing.services.validators import clean_davr, clean_summa, clean_text
from apps.core.exceptions import DomainError
from apps.core.periods import Period


class CleanSummaTests(SimpleTestCase):
    def test_yaroqli(self):
        for raw, expected in [
            (250000, 250000),
            ("250000", 250000),
            ("  250000 ", 250000),
            (Decimal("250000"), 250000),
            ("1e5", 100000),
            (Decimal("250000.00"), 250000),
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(clean_summa(raw), expected)

    def test_nol_va_manfiy(self):
        for raw in (0, "0", -1, "-250000", Decimal("-0.5")):
            with self.subTest(raw=raw), self.assertRaises(InvalidAmount):
                clean_summa(raw)

    def test_son_emas_yoki_chekli_emas(self):
        for raw in (None, "", "abc", "NaN", "Infinity", float("nan"), float("inf")):
            with self.subTest(raw=raw), self.assertRaises(InvalidAmount):
                clean_summa(raw)

    def test_kasr_qismi_rad_etiladi(self):
        with self.assertRaises(InvalidAmount):
            clean_summa("1000.50")

    def test_juda_katta(self):
        with self.assertRaises(InvalidAmount):
            clean_summa(10**12)
        self.assertEqual(clean_summa(10**12 - 1), 10**12 - 1)


class CleanDavrTests(SimpleTestCase):
    def test_period_va_sana_oyning_birinchi_kuniga(self):
        self.assertEqual(clean_davr(Period(2026, 12)), date(2026, 12, 1))
        self.assertEqual(clean_davr(date(2026, 12, 17)), date(2026, 12, 1))
        self.assertEqual(clean_davr(datetime(2026, 3, 31, 23, 59)), date(2026, 3, 1))

    def test_boshqa_tur_rad_etiladi(self):
        for raw in (None, "2026-12", 202612):
            with self.subTest(raw=raw), self.assertRaises(DomainError):
                clean_davr(raw)


class CleanTextTests(SimpleTestCase):
    def test_qirqadi_va_majburiy(self):
        self.assertEqual(clean_text("  izoh ", label="Izoh"), "izoh")
        self.assertEqual(clean_text(None, label="Izoh"), "")
        with self.assertRaises(DomainError):
            clean_text("   ", label="Sabab", required=True)

    def test_uzunlik(self):
        with self.assertRaises(DomainError):
            clean_text("x" * 256, label="Izoh")
