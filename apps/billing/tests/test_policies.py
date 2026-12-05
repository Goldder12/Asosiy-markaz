from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.billing.policies import PercentShare


def teacher(foiz):
    return SimpleNamespace(foiz=foiz)


class PercentShareTests(SimpleTestCase):
    def setUp(self):
        self.share = PercentShare()

    def test_oddiy_foiz(self):
        self.assertEqual(self.share.for_teacher(teacher(Decimal("40")), Decimal(250000)), 100000)

    def test_natija_decimal_va_butun(self):
        result = self.share.for_teacher(teacher(Decimal("40")), Decimal(250000))
        self.assertIsInstance(result, Decimal)
        self.assertEqual(result, result.to_integral_value())

    def test_half_up_yarim_yuqoriga(self):
        # 3 × 50% = 1.5 → 2; 1 × 50% = 0.5 → 1 (banker's emas)
        self.assertEqual(self.share.for_teacher(teacher(Decimal("50")), Decimal(3)), 2)
        self.assertEqual(self.share.for_teacher(teacher(Decimal("50")), Decimal(1)), 1)

    def test_kasr_foiz(self):
        # 12 345 × 33.33% = 4 114.5885 → 4 115 (kesib tashlanmaydi)
        self.assertEqual(self.share.for_teacher(teacher(Decimal("33.33")), Decimal(12345)), 4115)

    def test_nol_va_yuz_foiz(self):
        self.assertEqual(self.share.for_teacher(teacher(Decimal(0)), Decimal(300000)), 0)
        self.assertEqual(self.share.for_teacher(teacher(Decimal(100)), Decimal(300000)), 300000)

    def test_float_foiz_aralashmaydi(self):
        # foiz float bo'lib kelsa ham TypeError bermaydi (BIZ-09)
        self.assertEqual(self.share.for_teacher(teacher(40.0), Decimal(250000)), 100000)
