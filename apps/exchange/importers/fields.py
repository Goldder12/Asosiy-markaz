"""Import katagini tekshirish va tozalash: bir qoida — bitta joyda (BIZ-06, SEC-08).

`RowValues` xatolarni TO'PLAYDI (birinchisida to'xtamaydi): foydalanuvchi bitta qatorning
hamma muammosini birdan ko'radi. Django'ga bog'liq emas.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from apps.core.money import MONEY_MAX_DIGITS
from apps.core.validators import normalize_phone

from ..columns import normalize_header
from ..sanitize import FormulaCellError, clean_imported_text

PHONE_ERROR = "telefon +998XXXXXXXXX ko'rinishida bo'lishi kerak"
_TRUE = {"ha", "true", "1", "yes", "da"}
_FALSE = {"yoq", "false", "0", "no", "net"}
HOLAT_CHOICES = {"faol": "faol", "arxiv": "arxiv", "arxivda": "arxiv"}


class RowValues:
    """Bitta qatorning xom qiymatlari (`kalit → matn`) va ularni tekshiruvchi metodlar."""

    def __init__(self, raw: dict[str, str], labels: dict[str, str]):
        self.raw = raw
        self.labels = labels
        self.errors: list[str] = []

    def fail(self, key: str, message: str) -> None:
        self.errors.append(f"«{self.labels.get(key, key)}»: {message}")

    # -- matn
    def text(self, key: str, *, required: bool = False, max_length: int | None = None):
        """Tozalangan matn; bo'sh bo'lsa ''; xatoda None (xato `errors` ga yoziladi)."""
        try:
            value = clean_imported_text(self.raw.get(key, ""))
        except FormulaCellError as exc:
            self.fail(key, str(exc))
            return None
        value = " ".join(value.split()) if max_length and max_length <= 255 else value
        if not value:
            if required:
                self.fail(key, "majburiy maydon, bo'sh bo'lishi mumkin emas")
                return None
            return ""
        if max_length is not None and len(value) > max_length:
            self.fail(key, f"{max_length} belgidan oshmasligi kerak")
            return None
        return value

    def phone(self, key: str, *, required: bool = False):
        """`+998XXXXXXXXX`; bo'sh ixtiyoriy telefon → None."""
        value = self.text(key, required=required)
        if not value:  # xato (None) yoki ixtiyoriy bo'sh katak
            return None
        normalized = normalize_phone(value)
        if normalized is None:
            self.fail(key, PHONE_ERROR)
        return normalized

    # -- sonlar
    def _decimal(self, key: str, value: str):
        cleaned = value.replace(" ", "").replace("\u00a0", "").replace(",", ".")
        try:
            number = Decimal(cleaned)
        except InvalidOperation:
            self.fail(key, "son bo'lishi kerak")
            return None
        if not number.is_finite():
            self.fail(key, "son bo'lishi kerak")
            return None
        return number

    def money(self, key: str, *, required: bool = False):
        """Butun so'm, ≥ 0 (BIZ-09: faqat Decimal)."""
        value = self.text(key, required=required)
        if not value:
            return None
        number = self._decimal(key, value.replace(",", ""))  # 300,000 → 300000
        if number is None:
            return None
        if number < 0:
            self.fail(key, "0 yoki undan katta bo'lishi kerak")
        elif number != number.to_integral_value():
            self.fail(key, "butun so'mda bo'lishi kerak")
        elif number >= Decimal(10) ** MONEY_MAX_DIGITS:
            self.fail(key, "juda katta")
        else:
            return number.quantize(Decimal(1))
        return None

    def percent(self, key: str):
        """0–100, 2 xonali kasrgacha; bo'sh → None (chaqiruvchi standartni tanlaydi)."""
        value = self.text(key)
        if not value:
            return None
        number = self._decimal(key, value)
        if number is None:
            return None
        if not Decimal(0) <= number <= Decimal(100):
            self.fail(key, "0 dan 100 gacha bo'lishi kerak")
            return None
        return number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # -- tanlov
    def boolean(self, key: str):
        """Ha/Yo'q/True/False/1/0; bo'sh → None."""
        value = self.text(key)
        if not value:
            return None
        token = normalize_header(value)
        if token in _TRUE:
            return True
        if token in _FALSE:
            return False
        self.fail(key, "«Ha» yoki «Yo'q» bo'lishi kerak")
        return None

    def choice(self, key: str, choices: dict[str, str], *, hint: str, required: bool = False):
        """`choices`: normallashtirilgan nom → ichki qiymat. Bo'sh → None."""
        value = self.text(key, required=required)
        if not value:
            return None
        result = choices.get(normalize_header(value))
        if result is None:
            self.fail(key, f"noto'g'ri qiymat «{value}» ({hint})")
        return result
