"""Formula-injection himoyasi (SEC-08). Django'ga bog'liq emas.

Excel/LibreOffice `=`, `+`, `-`, `@` (va tab/CR) bilan boshlangan matnni formula deb
hisoblaydi (`=HYPERLINK(...)`, `@SUM(...)`, `+cmd|...`). Eksportda bunday matn oldiga `'` qo'yiladi;
importda esa formula kabi ko'rinadigan, belgilanmagan qiymat rad etiladi.
"""

from __future__ import annotations

import re

DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
ESCAPE = "'"

# Faqat raqam, bo'shliq, qavs va tire: funksiya chaqirib bo'lmaydi (telefon: +998 90 123-45-67).
_SAFE_NUMERIC = re.compile(r"[+-]?\d[\d ()\-]*")


class FormulaCellError(ValueError):
    """Importda formula kabi qiymat topildi."""


def is_formula_like(text: str) -> bool:
    if not text or text[0] not in DANGEROUS_PREFIXES:
        return False
    return _SAFE_NUMERIC.fullmatch(text.strip()) is None


def sanitize_cell(value):
    """Eksport: faqat matn tozalanadi; son, sana, None o'zgarmaydi."""
    if isinstance(value, str) and is_formula_like(value):
        return ESCAPE + value
    return value


def clean_imported_text(raw: str) -> str:
    """Import: `'=...` (eksport belgilagan) → `=...` matn sifatida qabul qilinadi (round-trip);
    belgisiz formula kabi qiymat — `FormulaCellError`."""
    text = (raw or "").strip()
    if text.startswith(ESCAPE) and is_formula_like(text[1:]):
        return text[1:]
    if is_formula_like(text):
        raise FormulaCellError(
            "Qiymat formula belgisi (=, +, -, @) bilan boshlanadi — oddiy matn kiriting."
        )
    return text
