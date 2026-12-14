"""Servislar tayanadigan tor interfeyslar (ISP, DIP).

Haqiqiy amalga oshirish — `repositories.py`; testlarda DB'siz soxta (fake) klass beriladi.
O'qish va yozish alohida: faqat o'qiydigan kod `*Reader` dan boshqasini bilmaydi.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Iterable

    from apps.students.models import Oquvchi

    from .models import Fan, Guruh, Yozilish


class FanReader(Protocol):
    def name_taken(self, nomi: str, exclude_pk: int | None = None) -> bool: ...

    def has_groups(self, fan: Fan) -> bool: ...


class FanWriter(Protocol):
    def create(self, **fields) -> Fan: ...

    def save(self, fan: Fan, update_fields=None) -> None: ...

    def delete(self, fan: Fan) -> None: ...


class FanStore(FanReader, FanWriter, Protocol):
    """FanService uchun to'liq kontrakt."""


class GuruhReader(Protocol):
    def name_taken(self, nomi: str, exclude_pk: int | None = None) -> bool: ...

    def open_enrollment_count(self, guruh: Guruh) -> int: ...


class GuruhWriter(Protocol):
    def create(self, **fields) -> Guruh: ...

    def save(self, guruh: Guruh, update_fields=None) -> None: ...


class GuruhStore(GuruhReader, GuruhWriter, Protocol):
    """GuruhService uchun to'liq kontrakt."""


class YozilishReader(Protocol):
    def find_open(self, oquvchi: Oquvchi, guruh: Guruh) -> Yozilish | None:
        """Shu o'quvchining shu guruhdagi faol yoki to'xtatilgan yozilishi (bo'lsa)."""

    def find_oquvchilar(self, ids: Iterable[int]) -> list[Oquvchi]: ...


class YozilishWriter(Protocol):
    def add(self, **fields) -> Yozilish: ...

    def save(self, yozilish: Yozilish, update_fields=None) -> None: ...


class YozilishStore(YozilishReader, YozilishWriter, Protocol):
    """YozilishService uchun to'liq kontrakt."""
