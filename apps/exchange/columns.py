"""Import/eksport ustunlari — BITTA manba (BUG-04).

Eksport sarlavhalari va import kutadigan ustunlar shu yerdan olinadi, shuning uchun
o'zi eksport qilgan fayl qayta import qilinadi. Bu modul Django'ga bog'liq emas.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_APOSTROPHES = str.maketrans("", "", "'`’ʻʼ‘´")
_SEPARATORS = re.compile(r"[\s_\-.]+")


def normalize_header(value: object) -> str:
    """\"Ota-onasi\", \"ota_onasi\", \"OTA ONASI\" → 'otaonasi'; \"O'qituvchi\" → 'oqituvchi'."""
    text = str(value or "").strip().casefold().translate(_APOSTROPHES)
    return _SEPARATORS.sub("", text)


@dataclass(frozen=True)
class Column:
    key: str  # ichki nom
    header: str  # eksportdagi va shablondagi sarlavha
    required: bool = False
    example: str = ""  # shablondagi namuna qiymat
    aliases: tuple[str, ...] = ()  # eski shablonlardagi nomlar (importda qabul qilinadi)

    @property
    def normalized(self) -> str:
        return normalize_header(self.header)

    @property
    def names(self) -> frozenset[str]:
        return frozenset({self.normalized, *(normalize_header(alias) for alias in self.aliases)})


# --- O'quvchilar -----------------------------------------------------------------------------
OQUVCHI_COLUMNS = (
    Column("ism", "Ism", required=True, example="Ali"),
    Column("familiya", "Familiya", required=True, example="Valiyev"),
    Column("telefon", "Telefon", required=True, example="+998901234567"),
    Column("maktab", "Maktab", required=True, example="5-maktab"),
    Column("manzil", "Manzil", example="Toshkent, Chilonzor"),
    Column("ota_onasi", "Ota-onasi", example="Valiyev Karim"),
    Column("ota_ona_telefon", "Ota-ona telefoni", example="+998901112233"),
    Column("holat", "Holat", example="Faol"),
)
OQUVCHI_READONLY = (Column("guruhlar", "Guruhlar"),)  # eksportda bor, importda e'tiborga olinmaydi

# --- O'qituvchilar ---------------------------------------------------------------------------
OQITUVCHI_COLUMNS = (
    Column("ism", "Ism", required=True, example="Dilshod Rahimov"),
    Column("telefon", "Telefon", required=True, example="+998901234567", aliases=("tel",)),
    Column("foiz", "Foiz", example="40"),
    Column("holat", "Holat", example="Faol"),
)

# --- Guruhlar --------------------------------------------------------------------------------
GURUH_COLUMNS = (
    Column("nomi", "Nomi", required=True, example="Matematika-1"),
    Column("fan", "Fan", required=True, example="Matematika"),
    Column("oqituvchi", "O'qituvchi", required=True, example="Dilshod Rahimov"),
    Column("daraja", "Daraja", required=True, example="Katta"),
    Column("narx", "Narx", required=True, example="300000"),
    Column("kutish", "Kutish ro'yxatida", example="Yo'q"),
    Column("holat", "Holat", example="Faol"),
)
GURUH_READONLY = (Column("oquvchilar_soni", "O'quvchilar soni"),)

# Faqat eksport (importi yo'q)
TOLOV_HEADERS = (
    "ID", "O'quvchi", "Telefon", "Guruh", "Fan", "O'qituvchi", "Davr", "Summa",
    "To'langan vaqt", "Qabul qilgan", "Holat", "Izoh",
)  # fmt: skip
STATISTIKA_HEADERS = ("Davr", "Fan", "Guruh", "To'lovlar soni", "Tushum")
MAOSH_HEADERS = ("Davr", "O'qituvchi", "Hisoblangan", "To'langan", "Tuzatish", "Jami")

# Mantiqiy qiymatlar va holatlar (eksportda yoziladigan matn)
HA, YOQ = "Ha", "Yo'q"
FAOL, ARXIV = "Faol", "Arxivda"
