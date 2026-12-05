from datetime import date

from django.test import SimpleTestCase

from apps.core.periods import OY_NOMLARI, Period


class PeriodTests(SimpleTestCase):
    def test_oy_nomlari_12_ta(self):
        self.assertEqual(len(OY_NOMLARI), 12)
        self.assertEqual(OY_NOMLARI[0], "Yanvar")
        self.assertEqual(OY_NOMLARI[11], "Dekabr")

    def test_str_va_first_day(self):
        period = Period(2026, 12)
        self.assertEqual(str(period), "Dekabr 2026")
        self.assertEqual(period.first_day(), date(2026, 12, 1))

    def test_from_date(self):
        self.assertEqual(Period.from_date(date(2026, 3, 17)), Period(2026, 3))

    def test_shift_yil_chegarasidan_o_tadi(self):
        self.assertEqual(Period(2026, 12).shift(1), Period(2027, 1))
        self.assertEqual(Period(2026, 1).shift(-1), Period(2025, 12))
        self.assertEqual(Period(2026, 5).shift(0), Period(2026, 5))

    def test_noto_g_ri_oy_rad_etiladi(self):
        for oy in (0, 13, -1):
            with self.assertRaises(ValueError):
                Period(2026, oy)

    def test_tartiblash(self):
        self.assertLess(Period(2025, 12), Period(2026, 1))
