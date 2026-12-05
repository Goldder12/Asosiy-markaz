from datetime import date

from django import forms
from django.test import SimpleTestCase

from apps.core.forms import PeriodField
from apps.core.periods import Period


class PeriodFieldTests(SimpleTestCase):
    def test_yaroqli(self):
        field = PeriodField()
        self.assertEqual(field.clean("2026-12"), Period(2026, 12))
        self.assertEqual(field.clean(" 2026-1 "), Period(2026, 1))
        self.assertEqual(field.clean(date(2026, 3, 17)), Period(2026, 3))
        self.assertEqual(field.clean(Period(2026, 5)), Period(2026, 5))

    def test_yaroqsiz(self):
        for raw in ("2026-13", "2026-00", "dekabr", "2026/12", "26-12", "1999-12", "2101-01"):
            with self.subTest(raw=raw), self.assertRaises(forms.ValidationError):
                PeriodField().clean(raw)

    def test_majburiy_va_ixtiyoriy(self):
        with self.assertRaises(forms.ValidationError):
            PeriodField().clean("")
        self.assertIsNone(PeriodField(required=False).clean(""))

    def test_prepare_value(self):
        field = PeriodField()
        self.assertEqual(field.prepare_value(Period(2026, 3)), "2026-03")
        self.assertEqual(field.prepare_value(date(2026, 12, 9)), "2026-12")
        self.assertEqual(field.prepare_value("2026-05"), "2026-05")

    def test_vidjet_oy_tanlagich(self):
        class F(forms.Form):
            davr = PeriodField(initial=Period(2026, 3))

        html = str(F()["davr"])
        self.assertIn('type="month"', html)
        self.assertIn('value="2026-03"', html)
