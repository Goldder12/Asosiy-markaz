"""O'qituvchi bo'yicha biznes qoidalar: yaratish, tahrirlash, arxivlash."""

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError

from apps.core.exceptions import DomainError
from apps.core.validators import normalize_phone, validate_percent

from .models import Oqituvchi
from .repositories import OqituvchiRepository

EDITABLE_FIELDS = ("ism", "telefon", "foiz")


class OqituvchiService:
    def __init__(self, repository=None):
        self.repository = repository or OqituvchiRepository()

    def create(self, data: Mapping) -> Oqituvchi:
        return self.repository.create(**self._clean(data))

    def update(self, oqituvchi: Oqituvchi, data: Mapping) -> Oqituvchi:
        for name, value in self._clean(data).items():
            setattr(oqituvchi, name, value)
        self.repository.save(oqituvchi)
        return oqituvchi

    def archive(self, oqituvchi: Oqituvchi) -> Oqituvchi:
        if not oqituvchi.faol:
            raise DomainError("O'qituvchi allaqachon arxivda.")
        oqituvchi.faol = False
        self.repository.save(oqituvchi, update_fields=["faol", "updated_at"])
        return oqituvchi

    def restore(self, oqituvchi: Oqituvchi) -> Oqituvchi:
        if oqituvchi.faol:
            raise DomainError("O'qituvchi arxivda emas.")
        oqituvchi.faol = True
        self.repository.save(oqituvchi, update_fields=["faol", "updated_at"])
        return oqituvchi

    @staticmethod
    def _clean(data: Mapping) -> dict:
        """Faqat ruxsat etilgan maydonlar (`maosh` yo'q); telefon normallashadi; foiz 0–100."""
        fields = {}
        for name in EDITABLE_FIELDS:
            if name not in data:
                continue
            value = data[name]
            if name == "ism":
                value = (value or "").strip()
            elif name == "telefon":
                value = normalize_phone(value or "")
                if value is None:
                    raise DomainError("Telefon raqami +998XXXXXXXXX ko'rinishida bo'lishi kerak.")
            else:  # foiz
                try:
                    value = Decimal(0) if value in (None, "") else Decimal(str(value))
                    validate_percent(value)
                except (InvalidOperation, ValidationError) as exc:
                    message = exc.messages[0] if isinstance(exc, ValidationError) else None
                    raise DomainError(message or "Foiz son bo'lishi kerak.") from exc
            fields[name] = value
        return fields
