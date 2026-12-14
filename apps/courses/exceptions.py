"""Kurslar modulining biznes istisnolari (view ularni xabar sifatida ko'rsatadi)."""

from apps.core.exceptions import DomainError


class DuplicateEnrollment(DomainError):
    default_message = "Bu o'quvchi shu guruhga allaqachon yozilgan."

    def __init__(self, oquvchi=None):
        message = f"{oquvchi} shu guruhga allaqachon yozilgan." if oquvchi else None
        super().__init__(message)
