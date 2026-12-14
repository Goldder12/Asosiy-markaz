"""Testlar uchun yordamchilar (test_*.py emas — avtomatik yig'ilmaydi)."""

from datetime import UTC, date, datetime

from django.contrib.auth import get_user_model

PASSWORD = "Sinov-parol-123"


def make_user(username: str, role: str = ""):
    """Berilgan rolli foydalanuvchi (rol bo'sh bo'lsa — rolsiz)."""
    user = get_user_model().objects.create_user(username, password=PASSWORD)
    user.profile.role = role
    user.profile.save()
    return user


class FixedClock:
    """Qat'iy vaqtli soat (`Clock` kontrakti). Standart: 2026-12-02 12:00 Toshkent (UTC+5)."""

    def __init__(self, now=None):
        self._now = now or datetime(2026, 12, 2, 7, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self._now

    def today(self) -> date:
        from django.utils import timezone

        return timezone.localtime(self._now).date()
