from decimal import Decimal

from django.test import SimpleTestCase

from apps.core.money import MoneyField, round_money


class MoneyTests(SimpleTestCase):
    def test_round_money_yarimi_yuqoriga(self):
        self.assertEqual(round_money("2.5"), Decimal("3"))
        self.assertEqual(round_money("2.49"), Decimal("2"))
        self.assertEqual(round_money(Decimal("250000.5")), Decimal("250001"))

    def test_standart_parametrlar(self):
        field = MoneyField()
        self.assertEqual(field.max_digits, 12)
        self.assertEqual(field.decimal_places, 0)

    def test_deconstruct_standart_parametrlarni_yozmaydi(self):
        _, _, _, kwargs = MoneyField().deconstruct()
        self.assertNotIn("max_digits", kwargs)
        self.assertNotIn("decimal_places", kwargs)
