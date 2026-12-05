from unittest import mock

from django.test import TestCase
from django.urls import reverse


class HealthTests(TestCase):
    def test_kirishsiz_ok(self):
        r = self.client.get(reverse("core:health"))
        self.assertEqual((r.status_code, r.json()), (200, {"status": "ok"}))

    def test_baza_xatosida_503(self):
        with mock.patch("apps.core.views.connection.cursor", side_effect=RuntimeError("x")):
            r = self.client.get(reverse("core:health"))
        self.assertEqual((r.status_code, r.json()), (503, {"status": "db_error"}))
