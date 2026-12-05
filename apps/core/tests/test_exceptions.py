from django.test import SimpleTestCase

from apps.core.exceptions import DomainError, DuplicatePayment, InsufficientBalance
from apps.core.periods import Period


class ExceptionTests(SimpleTestCase):
    def test_hammasi_domain_error(self):
        self.assertTrue(issubclass(InsufficientBalance, DomainError))
        self.assertTrue(issubclass(DuplicatePayment, DomainError))

    def test_xabarlar(self):
        self.assertEqual(str(DomainError()), "Amalni bajarib bo'lmadi.")
        self.assertEqual(str(DomainError("Xato")), "Xato")
        self.assertIn("Dekabr 2026", str(DuplicatePayment(Period(2026, 12))))
        self.assertTrue(str(DuplicatePayment()))
