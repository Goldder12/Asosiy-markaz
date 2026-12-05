from datetime import UTC, datetime

from django.test import SimpleTestCase

from apps.core.clock import SystemClock
from apps.core.money import format_som
from apps.core.testing import FixedClock


class ClockTests(SimpleTestCase):
    def test_fixed_clock(self):
        clock = FixedClock(datetime(2026, 12, 31, 20, 0, tzinfo=UTC))
        self.assertEqual(clock.now(), datetime(2026, 12, 31, 20, 0, tzinfo=UTC))
        self.assertEqual(clock.today().isoformat(), "2027-01-01")  # Toshkent UTC+5

    def test_system_clock_aware(self):
        self.assertIsNotNone(SystemClock().now().tzinfo)


class FormatSomTests(SimpleTestCase):
    def test_format(self):
        self.assertEqual(format_som(250000), "250 000 so'm")
        self.assertEqual(format_som("1234567"), "1 234 567 so'm")
        self.assertEqual(format_som(0), "0 so'm")
        self.assertEqual(format_som("2.5"), "3 so'm")
