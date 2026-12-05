"""Billing modulining biznes istisnolari (view ularni xabar sifatida ko'rsatadi)."""

from apps.core.exceptions import DomainError, DuplicatePayment, InsufficientBalance

__all__ = [
    "AlreadyCancelled",
    "DomainError",
    "DuplicatePayment",
    "InsufficientBalance",
    "InvalidAmount",
    "InvalidPayment",
]


class InvalidAmount(DomainError):
    default_message = "Summa noto'g'ri."


class InvalidPayment(DomainError):
    default_message = "To'lov ma'lumotlari noto'g'ri."


class AlreadyCancelled(DomainError):
    default_message = "To'lov allaqachon bekor qilingan."
