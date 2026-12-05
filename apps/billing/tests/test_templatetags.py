from django.test import TestCase

from apps.billing.templatetags.billing_tags import can_pay, can_view_billing
from apps.core.permissions import Role
from apps.core.testing import make_user


class BillingTagsTests(TestCase):
    def test_rollar(self):
        for role, expected in [
            (Role.ADMIN, True),
            (Role.KASSIR, True),
            (Role.KUZATUVCHI, False),
            ("", False),
        ]:
            user = make_user(f"u-{role or 'rolsiz'}", role)
            with self.subTest(role=role):
                self.assertEqual(can_pay(user), expected)
                self.assertEqual(can_view_billing(user), expected)
