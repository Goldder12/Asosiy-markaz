"""Soat abstraksiyasi: servislar `timezone.now()` ni o'zi chaqirmaydi (testda almashtiriladi)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Protocol

from django.utils import timezone


class Clock(Protocol):
    def now(self) -> datetime:
        """Timezone-aware hozirgi vaqt."""

    def today(self) -> date:
        """Mahalliy (Asia/Tashkent) bugungi sana."""


class SystemClock:
    def now(self) -> datetime:
        return timezone.now()

    def today(self) -> date:
        return timezone.localdate()
