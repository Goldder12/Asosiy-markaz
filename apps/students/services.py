"""O'quvchi bo'yicha biznes qoidalar: yaratish, tahrirlash, arxivlash."""

from collections.abc import Mapping

from apps.core.exceptions import DomainError
from apps.core.validators import normalize_phone

from .models import Oquvchi
from .repositories import OquvchiRepository

EDITABLE_FIELDS = ("ism", "familiya", "maktab", "manzil", "telefon", "ota_onasi", "ota_ona_telefon")
PHONE_FIELDS = ("telefon", "ota_ona_telefon")
PHONE_ERROR = "Telefon raqami +998XXXXXXXXX ko'rinishida bo'lishi kerak."


class OquvchiService:
    def __init__(self, repository=None):
        self.repository = repository or OquvchiRepository()

    def create(self, data: Mapping) -> Oquvchi:
        return self.repository.create(**self._clean(data))

    def update(self, oquvchi: Oquvchi, data: Mapping) -> Oquvchi:
        for name, value in self._clean(data).items():
            setattr(oquvchi, name, value)
        self.repository.save(oquvchi)
        return oquvchi

    def archive(self, oquvchi: Oquvchi) -> Oquvchi:
        if oquvchi.is_archived:
            raise DomainError("O'quvchi allaqachon arxivda.")
        oquvchi.holat = Oquvchi.Holat.ARXIV
        self.repository.save(oquvchi, update_fields=["holat", "updated_at"])
        return oquvchi

    def restore(self, oquvchi: Oquvchi) -> Oquvchi:
        if not oquvchi.is_archived:
            raise DomainError("O'quvchi arxivda emas.")
        oquvchi.holat = Oquvchi.Holat.FAOL
        self.repository.save(oquvchi, update_fields=["holat", "updated_at"])
        return oquvchi

    @staticmethod
    def _clean(data: Mapping) -> dict:
        """Faqat ruxsat etilgan maydonlar; telefonlar `+998XXXXXXXXX` ga keltiriladi."""
        fields = {}
        for name in EDITABLE_FIELDS:
            if name not in data:
                continue
            value = data[name]
            if isinstance(value, str):
                value = value.strip()
            if name in PHONE_FIELDS:
                if value:
                    value = normalize_phone(value)
                    if value is None:
                        raise DomainError(PHONE_ERROR)
                elif name == "telefon":
                    raise DomainError("Telefon raqami kiritilmagan.")
                else:
                    value = None
            elif name == "ota_onasi":
                value = value or None
            fields[name] = value
        return fields
