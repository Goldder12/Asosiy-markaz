from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from apps.core.validators import normalize_phone, validate_percent, validate_phone


class PhoneTests(SimpleTestCase):
    def test_normallashtirish(self):
        for raw in (
            "+998901234567",
            "998901234567",
            "901234567",
            "+998 90 123-45-67",
            "(90) 123 45 67",
        ):
            self.assertEqual(normalize_phone(raw), "+998901234567", raw)

    def test_yaroqsiz(self):
        for raw in (
            "",
            "   ",
            "12345",
            "+99890123456",
            "+9989012345678",
            "abc901234567",
            "+1 202 555 0143",
        ):
            self.assertIsNone(normalize_phone(raw), raw)

    def test_validate_phone(self):
        validate_phone("+998901234567")
        with self.assertRaises(ValidationError):
            validate_phone("123")


class PercentTests(SimpleTestCase):
    def test_chegaralar_kiradi(self):
        for value in (0, 100, 50.5, "33.33"):
            validate_percent(value)

    def test_chegaradan_tashqari(self):
        for value in (-0.01, 100.01, 150, "-5"):
            with self.assertRaises(ValidationError):
                validate_percent(value)

    def test_son_emas(self):
        with self.assertRaises(ValidationError):
            validate_percent("abc")
