from django.test import SimpleTestCase

from apps.core.templatetags.ui import oy_nomi, som


class UiFilterTests(SimpleTestCase):
    def test_som(self):
        self.assertEqual(som(250000), "250 000 so'm")
        self.assertEqual(som("1234567.5"), "1 234 568 so'm")
        self.assertEqual(som(None), "")
        self.assertEqual(som("abc"), "")

    def test_oy_nomi(self):
        self.assertEqual(oy_nomi(12), "Dekabr")
        self.assertEqual(oy_nomi("1"), "Yanvar")
        self.assertEqual(oy_nomi(13), "")
        self.assertEqual(oy_nomi(None), "")
