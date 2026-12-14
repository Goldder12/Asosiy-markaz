"""Eski loyiha bazasi (`db.sqlite3`) → yangi sxema. 6-qism, A bo'limi (STRUKTURE.md §8).

Bartaraf etiladi: DB-04 (toza boshlash, ma'lumot skript orqali), BIZ-04 (balans farqi
hujjatlashtiriladi va FAQAT tasdiqdan keyin tuzatiladi), BIZ-05/08/13 (guruhning fani va
o'qituvchisi, yozilishlar), BIZ-10 (oy matni → `davr`).

Ishlash tartibi (har bir bosqich xavfsiz — avval o'qish, keyin yozish):

    1) REJA (standart): eski bazani FAQAT O'QIYDI, hech narsa yozmaydi.
       Hisobot (`tmp/migration/hisobot.md`) va, noaniq holatlar bo'lsa, qo'lda hal qilish
       shabloni (`tmp/migration/qarorlar.shablon.json`) yoziladi. Noaniqlik bor ekan —
       chiqish kodi 2 va yuklash mumkin emas.
    2) Shablonni to'ldirib `--qarorlar` bilan qayta ishga tushiring, to noaniqlik qolmaguncha.
    3) `--apply`: eski bazaning zaxira nusxasi (`backups/legacy/`, git'ga tushmaydi) olinadi,
       BO'SH yangi bazaga BITTA tranzaksiyada yuklanadi, so'ng eski bilan solishtiriladi.
       Solishtirish mos kelmasa — hammasi bekor qilinadi (rollback).

Ledger: eski to'lovlar → `hisoblangan`, eski chiqimlar → `tolangan`. Eski `maosh` bilan hisob
o'rtasidagi farq bitta `tuzatish` yozuvi bo'ladi, lekin faqat buxgalter tasdiqlagandan keyin
(`--tuzatish-tasdiqlangan --tuzatish-izoh "Buxgalter F.I.Sh., sana"`).

Misol:
    python scripts/migrate_legacy_data.py /xavfsiz/joy/db.sqlite3
    python scripts/migrate_legacy_data.py /xavfsiz/joy/db.sqlite3 --qarorlar qarorlar.json
    python scripts/migrate_legacy_data.py /xavfsiz/joy/db.sqlite3 --qarorlar qarorlar.json --apply

Loyiha qatlamlari: toza mantiq (o'qish, reja, solishtirish, hisobot) Django'siz ishlaydi va
soxta qoidalar bilan sinaladi; Django faqat `--apply` da (`apply_plan`) kerak (DIP).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from apps.core.periods import OY_NOMLARI  # noqa: E402

TZ = ZoneInfo("Asia/Tashkent")
ZERO = Decimal(0)

# TZ/TD dagi hujjatlashtirilgan sonlar (faqat ma'lumot uchun; haqiqiy tekshiruv — eski baza bilan).
HUJJATDAGI_SONLAR = {"oquvchilar": 399, "guruhlar": 2, "tolovlar": 4, "chiqimlar": 3}

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_MANUAL = 2

REQUIRED_TABLES = (
    "appone_oquvchi",
    "appone_fan",
    "appone_fan_guruh",
    "appone_oqituvchi",
    "appone_oqituvchi_fani",
    "appone_chiqimlar",
    "apptwo_guruh",
    "apptwo_guruh_oquvchi",
    "apptwo_tolov",
)

RESOLUTION_KEYS = (
    "fan_nomi",
    "guruh_fan",
    "guruh_oqituvchi",
    "guruh_daraja",
    "oqituvchi_foiz",
    "tolov_davr",
    "tolov_bekor",
    "chiqim_davr",
)


class MigrationError(Exception):
    """Ko'chirishni to'xtatadigan xato (xabar foydalanuvchiga ko'rsatiladi)."""


# ---------------------------------------------------------------------------------------
# Oy matni → son (BIZ-10). Eski bazada o'zbekcha, xato yozilgan ("Decabr") va inglizcha
# nomlar uchragan; hammasi bitta jadvalga keltiriladi. Asl manba — `apps.core.periods`.
# ---------------------------------------------------------------------------------------
_ENGLISH_MONTHS = (
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
)  # fmt: skip


def _month_aliases() -> dict[str, int]:
    aliases = {name.lower(): number for number, name in enumerate(OY_NOMLARI, 1)}
    aliases.update({name: number for number, name in enumerate(_ENGLISH_MONTHS, 1)})
    aliases.update({"decabr": 12, "sentabr": 9, "oktabr": 10})
    return aliases


MONTH_ALIASES = _month_aliases()


def parse_oy(text) -> int | None:
    """'Decabr', ' MAY ', 'December' → oy raqami; tanib bo'lmasa None."""
    if text is None:
        return None
    return MONTH_ALIASES.get(str(text).strip().lower().rstrip("."))


def parse_davr(value) -> date | None:
    """Qo'lda berilgan davr: 'YYYY-MM' yoki 'YYYY-MM-DD' → oyning 1-kuni."""
    try:
        parts = str(value).strip().split("-")
        return date(int(parts[0]), int(parts[1]), 1)
    except (ValueError, IndexError):
        return None


def _normalize_label(value) -> str:
    return str(value or "").strip().lower().replace("’", "'").replace("ʻ", "'").replace("‘", "'")


DARAJA_MAP = {"katta": "katta", "o'rta": "orta", "orta": "orta", "kichik": "kichik"}


def months_apart(davr: date, vaqt: date) -> int:
    return abs((davr.year * 12 + davr.month) - (vaqt.year * 12 + vaqt.month))


# ---------------------------------------------------------------------------------------
# 1. Eski bazani o'qish (faqat o'qish rejimida)
# ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class LegacyOquvchi:
    id: int
    ism: str
    familiya: str
    manzil: str
    maktab: str
    telefon: str
    ota_onasi: str | None
    ota_ona_telefon: str | None
    oylik_tulov: Decimal


@dataclass(frozen=True)
class LegacyFan:
    id: int
    nomi: str


@dataclass(frozen=True)
class LegacyOqituvchi:
    id: int
    ism: str
    tel: str
    maosh: Decimal
    foiz: float


@dataclass(frozen=True)
class LegacyGuruh:
    id: int
    nomi: str
    daraja: str
    narx: Decimal
    kutish: bool


@dataclass(frozen=True)
class LegacyTolov:
    id: int
    oquvchi_id: int
    guruh_id: int
    fan_id: int | None
    oqituvchi_id: int
    summa: Decimal
    oy: str
    sana: datetime  # aware, UTC


@dataclass(frozen=True)
class LegacyChiqim:
    id: int
    oqituvchi_id: int
    summa: Decimal
    oy: str
    sana: date


@dataclass
class LegacyData:
    oquvchilar: list[LegacyOquvchi] = field(default_factory=list)
    fanlar: list[LegacyFan] = field(default_factory=list)
    oqituvchilar: list[LegacyOqituvchi] = field(default_factory=list)
    guruhlar: list[LegacyGuruh] = field(default_factory=list)
    tolovlar: list[LegacyTolov] = field(default_factory=list)
    chiqimlar: list[LegacyChiqim] = field(default_factory=list)
    fan_guruh: list[tuple[int, int]] = field(default_factory=list)  # (fan_id, guruh_id)
    guruh_oquvchi: list[tuple[int, int]] = field(default_factory=list)  # (guruh_id, oquvchi_id)
    oqituvchi_fani: list[tuple[int, int]] = field(default_factory=list)  # (oqituvchi_id, fan_id)


def _decimal(value) -> Decimal:
    return Decimal(str(value if value is not None else 0))


def _parse_datetime(value) -> datetime:
    """SQLite matni ('2025-06-05 10:11:12.123456') → aware UTC (eski loyiha `USE_TZ=True`, UTC)."""
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).strip())
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _parse_date(value) -> date:
    return date.fromisoformat(str(value).strip()[:10])


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_legacy(path: Path) -> LegacyData:
    """Eski bazani O'QISH rejimida ochadi (`mode=ro`): fayl o'zgarmaydi."""
    path = Path(path)
    if not path.is_file():
        raise MigrationError(f"Eski baza topilmadi: {path}")
    connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        existing = {
            row["name"]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        missing = [table for table in REQUIRED_TABLES if table not in existing]
        if missing:
            raise MigrationError(
                "Bu eski loyihaning bazasiga o'xshamaydi, jadvallar yo'q: " + ", ".join(missing)
            )
        return _read_tables(connection)
    except sqlite3.DatabaseError as exc:
        raise MigrationError(f"Eski bazani o'qib bo'lmadi: {exc}") from exc
    finally:
        connection.close()


def _rows(connection: sqlite3.Connection, table: str) -> list[sqlite3.Row]:
    return connection.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()  # noqa: S608


def _read_tables(connection: sqlite3.Connection) -> LegacyData:
    data = LegacyData()
    for r in _rows(connection, "appone_oquvchi"):
        data.oquvchilar.append(
            LegacyOquvchi(
                id=r["id"],
                ism=r["ism"] or "",
                familiya=r["familiya"] or "",
                manzil=r["manzil"] or "",
                maktab=r["maktab"] or "",
                telefon=r["telefon"] or "",
                ota_onasi=r["ota_onasi"],
                ota_ona_telefon=r["ota_ona_telefon"],
                oylik_tulov=_decimal(r["oylik_tulov"]),
            )
        )
    data.fanlar = [LegacyFan(r["id"], r["nomi"] or "") for r in _rows(connection, "appone_fan")]
    data.oqituvchilar = [
        LegacyOqituvchi(r["id"], r["ism"] or "", r["tel"] or "", _decimal(r["maosh"]), r["foiz"])
        for r in _rows(connection, "appone_oqituvchi")
    ]
    data.guruhlar = [
        LegacyGuruh(
            r["id"], r["nomi"] or "", r["daraja"] or "", _decimal(r["narx"]), bool(r["kutish"])
        )
        for r in _rows(connection, "apptwo_guruh")
    ]
    tolov_columns = {c["name"] for c in connection.execute("PRAGMA table_info(apptwo_tolov)")}
    for r in _rows(connection, "apptwo_tolov"):
        data.tolovlar.append(
            LegacyTolov(
                id=r["id"],
                oquvchi_id=r["oquvchi_id"],
                guruh_id=r["guruh_id"],
                fan_id=r["fan_id"] if "fan_id" in tolov_columns else None,
                oqituvchi_id=r["oqituvchi_id"],
                summa=_decimal(r["summa"]),
                oy=r["oy"] or "",
                sana=_parse_datetime(r["sana"]),
            )
        )
    data.chiqimlar = [
        LegacyChiqim(
            r["id"], r["oqituvchi_id"], _decimal(r["summa"]), r["oy"] or "", _parse_date(r["sana"])
        )
        for r in _rows(connection, "appone_chiqimlar")
    ]
    data.fan_guruh = [
        (r["fan_id"], r["guruh_id"]) for r in connection.execute("SELECT * FROM appone_fan_guruh")
    ]
    data.guruh_oquvchi = [
        (r["guruh_id"], r["oquvchi_id"])
        for r in connection.execute("SELECT * FROM apptwo_guruh_oquvchi")
    ]
    data.oqituvchi_fani = [
        (r["oqituvchi_id"], r["fan_id"])
        for r in connection.execute("SELECT * FROM appone_oqituvchi_fani")
    ]
    return data


# ---------------------------------------------------------------------------------------
# 2. Qo'lda hal qilish (qarorlar fayli) va muammolar jurnali
# ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Resolutions:
    """`qarorlar.json`: noaniq holatlar uchun inson qarori.

    {"guruh_fan": {"2": 1}, "guruh_oqituvchi": {"2": 3}, "tolov_davr": {"7": "2026-03"},
     "tolov_bekor": [9], "oqituvchi_foiz": {"1": 40}, "chiqim_davr": {"2": "2026-01"}, ...}
    `null` qiymatlar (shablonda to'ldirilmagan joylar) e'tiborga olinmaydi.
    """

    data: dict = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path | None) -> Resolutions:
        if path is None:
            return cls()
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise MigrationError(f"Qarorlar faylini o'qib bo'lmadi ({path}): {exc}") from exc
        if not isinstance(raw, dict):
            raise MigrationError("Qarorlar fayli JSON obyekt bo'lishi kerak.")
        data = {k: v for k, v in raw.items() if not str(k).startswith("_")}
        unknown = sorted(set(data) - set(RESOLUTION_KEYS))
        if unknown:
            raise MigrationError(
                f"Noma'lum kalit(lar): {', '.join(unknown)}. Ruxsat etilgan: "
                + ", ".join(RESOLUTION_KEYS)
            )
        return cls(data)

    def value(self, key: str, object_id):
        section = self.data.get(key)
        if not isinstance(section, dict):
            return None
        return section.get(str(object_id))

    def tolov_bekor(self) -> set[int]:
        return {int(x) for x in (self.data.get("tolov_bekor") or [])}


@dataclass
class Issue:
    kod: str
    xabar: str
    blocking: bool
    obyektlar: list[str] = field(default_factory=list)
    qaror: str | None = None  # qarorlar.json dagi kalit
    qaror_idlar: list[str] = field(default_factory=list)


class IssueLog:
    """Muammolarni kod bo'yicha guruhlaydi (399 ta telefon xatosi — bitta satr)."""

    def __init__(self) -> None:
        self._items: dict[str, Issue] = {}

    def add(
        self,
        kod: str,
        obyekt: str,
        xabar: str,
        *,
        blocking: bool = False,
        qaror: str | None = None,
        qaror_id=None,
    ) -> None:
        issue = self._items.setdefault(kod, Issue(kod, xabar, blocking, qaror=qaror))
        issue.obyektlar.append(obyekt)
        if qaror_id is not None:
            issue.qaror_idlar.append(str(qaror_id))

    @property
    def blocking(self) -> list[Issue]:
        return [i for i in self._items.values() if i.blocking]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self._items.values() if not i.blocking]

    def resolution_template(self) -> dict:
        template: dict = {
            "_yordam": (
                "null o'rniga qaror yozing: guruh_fan/guruh_oqituvchi — yangi bazadagi ID; "
                "tolov_davr/chiqim_davr — 'YYYY-MM'; oqituvchi_foiz — 0..100; "
                "fan_nomi — yangi nom; guruh_daraja — katta | orta | kichik. "
                "tolov_bekor — takroriy deb topilgan to'lov ID'lari ro'yxati (faqat buxgalter "
                "qarori bilan): bunday to'lov bekor qilingan holda ko'chiriladi."
            ),
            "tolov_bekor": [],
        }
        for issue in self.blocking:
            if issue.qaror and issue.qaror != "tolov_bekor":
                section = template.setdefault(issue.qaror, {})
                for object_id in issue.qaror_idlar:
                    section[object_id] = None
        return template


# ---------------------------------------------------------------------------------------
# 3. Reja: yangi sxemaga mos yozuvlar (hali bazaga tegmaydi)
# ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Rules:
    """Loyiha qoidalari (DIP): haqiqiy — `default_rules()`, testda — soxta."""

    normalize_phone: Callable[[str], str | None]
    share_for: Callable[[Decimal, Decimal], Decimal]  # (summa, foiz) → o'qituvchi ulushi


def default_rules() -> Rules:
    from apps.billing.policies import PercentShare
    from apps.core.validators import normalize_phone

    policy = PercentShare()

    def share_for(summa: Decimal, foiz: Decimal) -> Decimal:
        return policy.for_teacher(SimpleNamespace(foiz=foiz), summa)

    return Rules(normalize_phone=normalize_phone, share_for=share_for)


@dataclass(frozen=True)
class Options:
    today: date
    tuzatish_tasdiqlangan: bool = False
    tuzatish_izoh: str = ""


@dataclass(frozen=True)
class PFan:
    id: int
    nomi: str


@dataclass(frozen=True)
class POqituvchi:
    id: int
    ism: str
    telefon: str
    foiz: Decimal


@dataclass(frozen=True)
class POquvchi:
    id: int
    ism: str
    familiya: str
    manzil: str
    maktab: str
    telefon: str
    ota_onasi: str | None
    ota_ona_telefon: str | None


@dataclass(frozen=True)
class PGuruh:
    id: int
    nomi: str
    fan_id: int
    oqituvchi_id: int
    daraja: str
    narx: Decimal
    kutish: bool


@dataclass(frozen=True)
class PYozilish:
    oquvchi_id: int
    guruh_id: int
    boshlangan: date
    tugagan: date | None
    holat: str  # faol | tugagan


@dataclass(frozen=True)
class PTolov:
    legacy_id: int
    oquvchi_id: int
    guruh_id: int
    oqituvchi_id: int  # eski bazada ulush YOZILGAN o'qituvchi
    davr: date
    summa: Decimal
    tolangan_vaqt: datetime
    bekor: bool
    izoh: str


@dataclass(frozen=True)
class PChiqim:
    legacy_id: int
    oqituvchi_id: int
    summa: Decimal
    davr: date
    sana: datetime


@dataclass(frozen=True)
class PLedger:
    oqituvchi_id: int
    turi: str
    summa: Decimal
    davr: date
    izoh: str
    tolov_legacy_id: int | None = None
    chiqim_legacy_id: int | None = None


@dataclass
class Plan:
    fanlar: list[PFan] = field(default_factory=list)
    oqituvchilar: list[POqituvchi] = field(default_factory=list)
    oquvchilar: list[POquvchi] = field(default_factory=list)
    guruhlar: list[PGuruh] = field(default_factory=list)
    yozilishlar: list[PYozilish] = field(default_factory=list)
    tolovlar: list[PTolov] = field(default_factory=list)
    chiqimlar: list[PChiqim] = field(default_factory=list)
    ledger: list[PLedger] = field(default_factory=list)
    issues: IssueLog = field(default_factory=IssueLog)
    tuzatish_taklifi: dict[int, Decimal] = field(default_factory=dict)  # maosh − hisob
    tuzatish_qollandi: bool = False
    chegirma_farqi: list[int] = field(default_factory=list)  # oylik_tulov ≠ guruh narxi


class _Builder:
    def __init__(
        self, data: LegacyData, rules: Rules, resolutions: Resolutions, options: Options
    ) -> None:
        self.data = data
        self.rules = rules
        self.res = resolutions
        self.opt = options
        self.plan = Plan()
        self.log = self.plan.issues
        self.fan_ids = {f.id for f in data.fanlar}
        self.oqituvchi_ids = {o.id for o in data.oqituvchilar}
        self.oquvchi_ids = {o.id for o in data.oquvchilar}
        self.guruh_by_id = {g.id: g for g in data.guruhlar}
        self.foiz: dict[int, Decimal] = {}
        self.tolov_by_guruh: dict[int, list[LegacyTolov]] = defaultdict(list)
        for tolov in sorted(data.tolovlar, key=lambda t: t.id):
            self.tolov_by_guruh[tolov.guruh_id].append(tolov)

    # -- yig'ish ------------------------------------------------------------------------
    def build(self) -> Plan:
        self._fanlar()
        self._oqituvchilar()
        self._oquvchilar()
        self._guruhlar()
        self._tolovlar_va_yozilishlar()
        self._chiqimlar()
        self._tuzatish()
        self._chegirma_farqi()
        return self.plan

    # -- yordamchilar -------------------------------------------------------------------
    def _phone(self, raw, obyekt: str, *, majburiy: bool) -> str | None:
        text = (raw or "").strip()
        if not text:
            return "" if majburiy else None
        normal = self.rules.normalize_phone(text)
        if normal:
            return normal
        self.log.add(
            "telefon_yaroqsiz",
            obyekt,
            "Telefon +998XXXXXXXXX ko'rinishiga keltirib bo'lmadi; eski qiymat saqlandi "
            "(keyinroq tahrirlang).",
        )
        return text[:20]

    def _davr_from_oy(
        self, oy, vaqt: date, *, kalit: str, obyekt: str, object_id: int
    ) -> date | None:
        override = self.res.value(kalit, object_id)
        if override is not None:
            davr = parse_davr(override)
            if davr is None:
                self.log.add(
                    f"{kalit}_qaror_xato",
                    obyekt,
                    f"`{kalit}` qarori 'YYYY-MM' ko'rinishida bo'lishi kerak.",
                    blocking=True,
                    qaror=kalit,
                    qaror_id=object_id,
                )
            return davr
        number = parse_oy(oy)
        if number is None:
            self.log.add(
                f"{kalit}_oy_notanish",
                obyekt,
                "Oy nomini tanib bo'lmadi (qarorlar faylida davrni belgilang).",
                blocking=True,
                qaror=kalit,
                qaror_id=object_id,
            )
            return None
        davr = date(vaqt.year, number, 1)
        if months_apart(davr, vaqt) > 6:
            self.log.add(
                f"{kalit}_sanadan_uzoq",
                obyekt,
                "Oy ko'rsatilgan sanadan 6 oydan ko'p uzoqda (yil noto'g'ri bo'lishi mumkin) — "
                "buxgalter tekshirsin.",
            )
        return davr

    # -- fanlar -------------------------------------------------------------------------
    def _fanlar(self) -> None:
        seen: dict[str, int] = {}
        for fan in self.data.fanlar:
            nomi = (self.res.value("fan_nomi", fan.id) or fan.nomi).strip()
            obyekt = f"fan#{fan.id}"
            if not nomi:
                self.log.add(
                    "fan_nomi_bosh", obyekt, "Fan nomi bo'sh.", blocking=True,
                    qaror="fan_nomi", qaror_id=fan.id,
                )  # fmt: skip
                continue
            if nomi in seen:
                self.log.add(
                    "fan_nomi_takror",
                    f"{obyekt} (fan#{seen[nomi]} bilan bir xil nom)",
                    "Fan nomi noyob bo'lishi kerak: biriga yangi nom bering.",
                    blocking=True,
                    qaror="fan_nomi",
                    qaror_id=fan.id,
                )
                continue
            seen[nomi] = fan.id
            self.plan.fanlar.append(PFan(fan.id, nomi))

    # -- o'qituvchilar ------------------------------------------------------------------
    def _oqituvchilar(self) -> None:
        for oqituvchi in self.data.oqituvchilar:
            obyekt = f"oqituvchi#{oqituvchi.id}"
            override = self.res.value("oqituvchi_foiz", oqituvchi.id)
            raw = override if override is not None else oqituvchi.foiz
            try:
                foiz = Decimal(str(round(float(raw or 0), 2))).quantize(Decimal("0.01"))
            except (ValueError, ArithmeticError):
                foiz = Decimal(-1)
            if not Decimal(0) <= foiz <= Decimal(100):
                self.log.add(
                    "oqituvchi_foiz",
                    f"{obyekt} (eski qiymat: {oqituvchi.foiz})",
                    "Foiz 0 dan 100 gacha bo'lishi kerak.",
                    blocking=True,
                    qaror="oqituvchi_foiz",
                    qaror_id=oqituvchi.id,
                )
                continue
            self.foiz[oqituvchi.id] = foiz
            self.plan.oqituvchilar.append(
                POqituvchi(
                    id=oqituvchi.id,
                    ism=oqituvchi.ism.strip(),
                    telefon=self._phone(oqituvchi.tel, obyekt, majburiy=True) or "",
                    foiz=foiz,
                )
            )

    # -- o'quvchilar --------------------------------------------------------------------
    def _oquvchilar(self) -> None:
        for o in self.data.oquvchilar:
            obyekt = f"oquvchi#{o.id}"
            self.plan.oquvchilar.append(
                POquvchi(
                    id=o.id,
                    ism=o.ism.strip(),
                    familiya=o.familiya.strip(),
                    manzil=o.manzil.strip(),
                    maktab=o.maktab.strip(),
                    telefon=self._phone(o.telefon, obyekt, majburiy=True) or "",
                    ota_onasi=(o.ota_onasi or "").strip() or None,
                    ota_ona_telefon=self._phone(o.ota_ona_telefon, obyekt, majburiy=False),
                )
            )

    # -- guruhlar -----------------------------------------------------------------------
    def _guruhlar(self) -> None:
        for guruh in self.data.guruhlar:
            obyekt = f"guruh#{guruh.id}"
            daraja = self._daraja(guruh, obyekt)
            fan_id = self._guruh_fani(guruh, obyekt)
            oqituvchi_id = self._guruh_oqituvchisi(guruh, fan_id, obyekt)
            if daraja is None or fan_id is None or oqituvchi_id is None:
                continue
            self.plan.guruhlar.append(
                PGuruh(
                    guruh.id,
                    guruh.nomi.strip(),
                    fan_id,
                    oqituvchi_id,
                    daraja,
                    guruh.narx,
                    guruh.kutish,
                )
            )

    def _daraja(self, guruh: LegacyGuruh, obyekt: str) -> str | None:
        override = self.res.value("guruh_daraja", guruh.id)
        daraja = DARAJA_MAP.get(
            _normalize_label(override if override is not None else guruh.daraja)
        )
        if daraja is None:
            self.log.add(
                "guruh_daraja",
                f"{obyekt} (eski qiymat: {guruh.daraja!r})",
                "Daraja tanilmadi (katta / orta / kichik).",
                blocking=True,
                qaror="guruh_daraja",
                qaror_id=guruh.id,
            )
        return daraja

    def _guruh_fani(self, guruh: LegacyGuruh, obyekt: str) -> int | None:
        planned = {f.id for f in self.plan.fanlar}
        override = self.res.value("guruh_fan", guruh.id)
        if override is not None:
            fan_id = int(override)
            if fan_id in planned:
                return fan_id
            self.log.add(
                "guruh_fan_yoq", f"{obyekt} (qaror: fan#{fan_id})",
                "Qarorda ko'rsatilgan fan mavjud emas.", blocking=True,
                qaror="guruh_fan", qaror_id=guruh.id,
            )  # fmt: skip
            return None
        candidates = sorted({f for f, g in self.data.fan_guruh if g == guruh.id} & self.fan_ids)
        if len(candidates) == 1:
            return candidates[0] if candidates[0] in planned else None
        if not candidates:  # to'lovlardan: aniq bitta fan bo'lsa
            from_tolov = sorted(
                {t.fan_id for t in self.tolov_by_guruh[guruh.id] if t.fan_id in self.fan_ids}
            )
            if len(from_tolov) == 1:
                self.log.add(
                    "guruh_fan_tolovdan",
                    f"{obyekt} → fan#{from_tolov[0]}",
                    "Guruhning fani eski bog'lanishda yo'q edi; to'lovlardagi yagona fan olindi "
                    "(tekshiring).",
                )
                return from_tolov[0] if from_tolov[0] in planned else None
        self.log.add(
            "guruh_fan",
            f"{obyekt} (fanlar: {candidates or 'yo`q'})",
            "Guruhning fani aniq emas (bir guruh — bir fan): qaror kerak.",
            blocking=True,
            qaror="guruh_fan",
            qaror_id=guruh.id,
        )
        return None

    def _guruh_oqituvchisi(self, guruh: LegacyGuruh, fan_id: int | None, obyekt: str) -> int | None:
        override = self.res.value("guruh_oqituvchi", guruh.id)
        known = {o.id for o in self.plan.oqituvchilar}
        if override is not None:
            oqituvchi_id = int(override)
            if oqituvchi_id in known:
                return oqituvchi_id
            self.log.add(
                "guruh_oqituvchi_yoq", f"{obyekt} (qaror: oqituvchi#{oqituvchi_id})",
                "Qarorda ko'rsatilgan o'qituvchi mavjud emas.", blocking=True,
                qaror="guruh_oqituvchi", qaror_id=guruh.id,
            )  # fmt: skip
            return None
        counts = Counter(t.oqituvchi_id for t in self.tolov_by_guruh[guruh.id])
        ranked = counts.most_common()
        if ranked and (len(ranked) == 1 or ranked[0][1] > ranked[1][1]):
            top = ranked[0][0]
            if len(ranked) > 1:
                self.log.add(
                    "guruh_oqituvchi_bir_nechta",
                    f"{obyekt} → oqituvchi#{top} (to'lov olganlar: {sorted(counts)})",
                    "Guruh to'lovlari bir nechta o'qituvchiga yozilgan; eng ko'pi olindi.",
                )
            return top if top in known else None
        if not ranked and fan_id is not None:  # to'lov yo'q: fanni o'qitadigan yagona o'qituvchi
            teachers = sorted({o for o, f in self.data.oqituvchi_fani if f == fan_id} & known)
            if len(teachers) == 1:
                self.log.add(
                    "guruh_oqituvchi_taxmin",
                    f"{obyekt} → oqituvchi#{teachers[0]}",
                    "Guruhda to'lov yo'q; fanni o'qitadigan YAGONA o'qituvchi taxmin qilindi "
                    "(tekshiring).",
                )
                return teachers[0]
        self.log.add(
            "guruh_oqituvchi",
            f"{obyekt} (to'lov olganlar: {dict(counts) or 'yo`q'})",
            "Guruhning o'qituvchisi aniq emas: qaror kerak.",
            blocking=True,
            qaror="guruh_oqituvchi",
            qaror_id=guruh.id,
        )
        return None

    # -- to'lovlar, yozilishlar, ulushlar -----------------------------------------------
    def _tolovlar_va_yozilishlar(self) -> None:
        bekor_ids = self.res.tolov_bekor()
        active: dict[tuple[int, int, date], int] = {}
        for tolov in sorted(self.data.tolovlar, key=lambda t: t.id):
            planned = self._plan_tolov(tolov, bekor_ids, active)
            if planned is not None:
                self.plan.tolovlar.append(planned)
        self._yozilishlar()
        self._ulushlar()

    def _plan_tolov(self, t: LegacyTolov, bekor_ids: set[int], active) -> PTolov | None:
        obyekt = f"tolov#{t.id}"
        if t.oquvchi_id not in self.oquvchi_ids or t.guruh_id not in self.guruh_by_id:
            self.log.add(
                "tolov_boglanish", obyekt, "To'lov mavjud bo'lmagan o'quvchi/guruhga bog'langan.",
                blocking=True,
            )  # fmt: skip
            return None
        if t.oqituvchi_id not in self.oqituvchi_ids:
            self.log.add(
                "tolov_oqituvchi", obyekt, "To'lovdagi o'qituvchi mavjud emas.", blocking=True
            )
            return None
        if t.summa <= 0:
            self.log.add(
                "tolov_summa", obyekt,
                "To'lov summasi 0 yoki manfiy (yangi sxema buni rad etadi): eski bazada tuzating.",
                blocking=True,
            )  # fmt: skip
            return None
        local_date = t.sana.astimezone(TZ).date()
        davr = self._davr_from_oy(
            t.oy, local_date, kalit="tolov_davr", obyekt=obyekt, object_id=t.id
        )
        if davr is None:
            return None
        bekor = t.id in bekor_ids
        key = (t.oquvchi_id, t.guruh_id, davr)
        if not bekor:
            if key in active:
                self.log.add(
                    "tolov_takror",
                    f"{obyekt} ↔ tolov#{active[key]}",
                    "Bir o'quvchi, bir guruh, bir oy uchun ikkita to'lov (BIZ-11). Buxgalter qaror "
                    "qilsin: davrni o'zgartirish (tolov_davr) yoki bekor qilish (tolov_bekor).",
                    blocking=True,
                    qaror="tolov_davr",
                    qaror_id=t.id,
                )
                return None
            active[key] = t.id
        return PTolov(
            legacy_id=t.id,
            oquvchi_id=t.oquvchi_id,
            guruh_id=t.guruh_id,
            oqituvchi_id=t.oqituvchi_id,
            davr=davr,
            summa=t.summa,
            tolangan_vaqt=t.sana,
            bekor=bekor,
            izoh=f"Ko'chirildi: eski to'lov #{t.id}",
        )

    def _yozilishlar(self) -> None:
        by_pair: dict[tuple[int, int], list[LegacyTolov]] = defaultdict(list)
        for tolov in self.data.tolovlar:
            by_pair[(tolov.oquvchi_id, tolov.guruh_id)].append(tolov)
        members: dict[tuple[int, int], None] = {}
        for guruh_id, oquvchi_id in self.data.guruh_oquvchi:
            if guruh_id in self.guruh_by_id and oquvchi_id in self.oquvchi_ids:
                members[(oquvchi_id, guruh_id)] = None
            else:
                self.log.add(
                    "yozilish_boglanish",
                    f"guruh#{guruh_id}/oquvchi#{oquvchi_id}",
                    "Guruh-o'quvchi bog'lanishi mavjud bo'lmagan yozuvga ishora qiladi; tashlandi.",
                )
        planned_guruhlar = {g.id for g in self.plan.guruhlar}
        current_pairs = set(self.data.guruh_oquvchi)
        for pair in list(by_pair):
            oquvchi_id, guruh_id = pair
            if (
                pair not in members
                and oquvchi_id in self.oquvchi_ids
                and guruh_id in self.guruh_by_id
            ):
                members.setdefault(pair, None)
                self.log.add(
                    "yozilishsiz_tolov",
                    f"oquvchi#{oquvchi_id}/guruh#{guruh_id}",
                    "To'lov bor, lekin o'quvchi guruhda emas (BIZ-07 oqibati bo'lishi mumkin): "
                    "'tugagan' yozilish yaratildi.",
                )
        for oquvchi_id, guruh_id in members:
            if guruh_id not in planned_guruhlar:
                continue
            dates = sorted(
                t.sana.astimezone(TZ).date() for t in by_pair.get((oquvchi_id, guruh_id), [])
            )
            currently_member = (guruh_id, oquvchi_id) in current_pairs
            boshlangan = dates[0] if dates else self.opt.today
            tugagan = None if currently_member else dates[-1]
            self.plan.yozilishlar.append(
                PYozilish(
                    oquvchi_id,
                    guruh_id,
                    boshlangan,
                    tugagan,
                    "faol" if currently_member else "tugagan",
                )
            )

    def _ulushlar(self) -> None:
        """Har to'lov uchun `hisoblangan` (eski bazada ulush yozilgan o'qituvchiga)."""
        guruhlar = {g.id: g for g in self.plan.guruhlar}
        for tolov in self.plan.tolovlar:
            foiz = self.foiz.get(tolov.oqituvchi_id)
            if foiz is None:
                continue
            guruh = guruhlar.get(tolov.guruh_id)
            if guruh is not None and guruh.oqituvchi_id != tolov.oqituvchi_id:
                self.log.add(
                    "tolov_oqituvchisi_farq",
                    f"tolov#{tolov.legacy_id}",
                    "To'lovda ulush yozilgan o'qituvchi guruhning o'qituvchisidan farq qiladi; "
                    "ledger eski ulush egasiga yozildi.",
                )
            ulush = self.rules.share_for(tolov.summa, foiz)
            if ulush > 0:
                self.plan.ledger.append(
                    PLedger(
                        tolov.oqituvchi_id, "hisoblangan", ulush, tolov.davr, tolov.izoh,
                        tolov_legacy_id=tolov.legacy_id,
                    )
                )  # fmt: skip
                if tolov.bekor:
                    self.plan.ledger.append(
                        PLedger(
                            tolov.oqituvchi_id, "storno", -ulush, tolov.davr,
                            f"Bekor qilingan (buxgalter qarori): eski to'lov #{tolov.legacy_id}",
                            tolov_legacy_id=tolov.legacy_id,
                        )
                    )  # fmt: skip

    # -- chiqimlar ----------------------------------------------------------------------
    def _chiqimlar(self) -> None:
        for c in sorted(self.data.chiqimlar, key=lambda x: x.id):
            obyekt = f"chiqim#{c.id}"
            if c.oqituvchi_id not in self.oqituvchi_ids:
                self.log.add(
                    "chiqim_oqituvchi", obyekt, "Chiqimdagi o'qituvchi mavjud emas.", blocking=True
                )
                continue
            if c.summa <= 0:
                self.log.add(
                    "chiqim_summa", obyekt, "Chiqim summasi 0 yoki manfiy: eski bazada tuzating.",
                    blocking=True,
                )  # fmt: skip
                continue
            davr = self._davr_from_oy(
                c.oy, c.sana, kalit="chiqim_davr", obyekt=obyekt, object_id=c.id
            )
            if davr is None:
                continue
            sana = datetime.combine(c.sana, time(12, 0), tzinfo=TZ).astimezone(UTC)
            self.plan.chiqimlar.append(PChiqim(c.id, c.oqituvchi_id, c.summa, davr, sana))
            self.plan.ledger.append(
                PLedger(
                    c.oqituvchi_id, "tolangan", -c.summa, davr,
                    f"Ko'chirildi: eski chiqim #{c.id}", chiqim_legacy_id=c.id,
                )
            )  # fmt: skip

    # -- balans farqi (BIZ-04) ----------------------------------------------------------
    def _tuzatish(self) -> None:
        computed: dict[int, Decimal] = defaultdict(lambda: ZERO)
        for row in self.plan.ledger:
            computed[row.oqituvchi_id] += row.summa
        for oqituvchi in self.data.oqituvchilar:
            if oqituvchi.id not in self.foiz:
                continue
            farq = oqituvchi.maosh - computed[oqituvchi.id]
            if farq == 0:
                continue
            self.plan.tuzatish_taklifi[oqituvchi.id] = farq
            self.log.add(
                "balans_farqi",
                f"oqituvchi#{oqituvchi.id}: eski {oqituvchi.maosh}, hisob {computed[oqituvchi.id]}, "
                f"farq {farq}",
                "Eski `maosh` bilan to'lov/chiqimlardan hisoblangan balans mos emas (BIZ-04). "
                "Buxgalter tasdiqlamaguncha tuzatish yozilmaydi.",
            )
        if not (self.opt.tuzatish_tasdiqlangan and self.plan.tuzatish_taklifi):
            return
        izoh = f"Eski bazadagi balansga moslash (BIZ-04). Tasdiqladi: {self.opt.tuzatish_izoh}"[
            :255
        ]
        first = self.opt.today.replace(day=1)
        for oqituvchi_id, farq in sorted(self.plan.tuzatish_taklifi.items()):
            self.plan.ledger.append(PLedger(oqituvchi_id, "tuzatish", farq, first, izoh))
        self.plan.tuzatish_qollandi = True

    def _chegirma_farqi(self) -> None:
        """Eski `oylik_tulov` hech bir guruh narxiga mos kelmaydigan o'quvchilar (faqat ma'lumot)."""
        narxlar_by_oquvchi: dict[int, set[Decimal]] = defaultdict(set)
        for guruh_id, oquvchi_id in self.data.guruh_oquvchi:
            guruh = self.guruh_by_id.get(guruh_id)
            if guruh is not None:
                narxlar_by_oquvchi[oquvchi_id].add(guruh.narx)
        for oquvchi in self.data.oquvchilar:
            narxlar = narxlar_by_oquvchi.get(oquvchi.id)
            if narxlar and oquvchi.oylik_tulov not in narxlar:
                self.plan.chegirma_farqi.append(oquvchi.id)


def build_plan(data: LegacyData, rules: Rules, resolutions: Resolutions, options: Options) -> Plan:
    return _Builder(data, rules, resolutions, options).build()


# ---------------------------------------------------------------------------------------
# 4. Solishtirish (eski ↔ yangi)
# ---------------------------------------------------------------------------------------
@dataclass
class Totals:
    oquvchilar: int = 0
    guruhlar: int = 0
    fanlar: int = 0
    oqituvchilar: int = 0
    yozilishlar: int = 0
    tolovlar: int = 0
    tolov_summa: Decimal = ZERO
    chiqimlar: int = 0
    chiqim_summa: Decimal = ZERO
    ledger_turi: dict[str, Decimal] = field(default_factory=dict)  # tur → yig'indi
    balans: dict[int, Decimal] = field(default_factory=dict)  # o'qituvchi → balans


def legacy_totals(data: LegacyData) -> Totals:
    return Totals(
        oquvchilar=len(data.oquvchilar),
        guruhlar=len(data.guruhlar),
        fanlar=len(data.fanlar),
        oqituvchilar=len(data.oqituvchilar),
        yozilishlar=len(set(data.guruh_oquvchi)),
        tolovlar=len(data.tolovlar),
        tolov_summa=sum((t.summa for t in data.tolovlar), ZERO),
        chiqimlar=len(data.chiqimlar),
        chiqim_summa=sum((c.summa for c in data.chiqimlar), ZERO),
        balans={o.id: o.maosh for o in data.oqituvchilar},
    )


def plan_totals(plan: Plan) -> Totals:
    by_turi: dict[str, Decimal] = defaultdict(lambda: ZERO)
    balans: dict[int, Decimal] = {o.id: ZERO for o in plan.oqituvchilar}
    for row in plan.ledger:
        by_turi[row.turi] += row.summa
        balans[row.oqituvchi_id] = balans.get(row.oqituvchi_id, ZERO) + row.summa
    return Totals(
        oquvchilar=len(plan.oquvchilar),
        guruhlar=len(plan.guruhlar),
        fanlar=len(plan.fanlar),
        oqituvchilar=len(plan.oqituvchilar),
        yozilishlar=len(plan.yozilishlar),
        tolovlar=len(plan.tolovlar),
        tolov_summa=sum((t.summa for t in plan.tolovlar), ZERO),
        chiqimlar=len(plan.chiqimlar),
        chiqim_summa=sum((c.summa for c in plan.chiqimlar), ZERO),
        ledger_turi=dict(by_turi),
        balans=balans,
    )


@dataclass(frozen=True)
class Check:
    nomi: str
    eski: object
    yangi: object
    ok: bool
    majburiy: bool = True

    @property
    def failed(self) -> bool:
        return self.majburiy and not self.ok


def build_checks(
    legacy: Totals, new: Totals, expected_balans: dict[int, Decimal], *, tuzatish_qollandi: bool
) -> list[Check]:
    """Eski ↔ yangi solishtirish. `majburiy` tekshiruv buzilsa — yuklash bekor qilinadi."""
    checks: list[Check] = []
    for nomi, label in (
        ("oquvchilar", "O'quvchilar soni"),
        ("fanlar", "Fanlar soni"),
        ("oqituvchilar", "O'qituvchilar soni"),
        ("guruhlar", "Guruhlar soni"),
        ("tolovlar", "To'lovlar soni"),
        ("chiqimlar", "Chiqimlar soni"),
    ):
        eski, yangi = getattr(legacy, nomi), getattr(new, nomi)
        checks.append(Check(label, eski, yangi, eski == yangi))
    checks.append(
        Check(
            "To'lovlar jami (so'm)",
            legacy.tolov_summa,
            new.tolov_summa,
            legacy.tolov_summa == new.tolov_summa,
        )
    )
    checks.append(
        Check(
            "Chiqimlar jami (so'm)",
            legacy.chiqim_summa,
            new.chiqim_summa,
            legacy.chiqim_summa == new.chiqim_summa,
        )
    )
    tolangan = new.ledger_turi.get("tolangan", ZERO)
    checks.append(
        Check(
            "Ledger 'tolangan' = −chiqimlar",
            -legacy.chiqim_summa,
            tolangan,
            tolangan == -legacy.chiqim_summa,
        )
    )
    mismatched = {
        oid: (expected_balans.get(oid, ZERO), new.balans.get(oid, ZERO))
        for oid in set(expected_balans) | set(new.balans)
        if expected_balans.get(oid, ZERO) != new.balans.get(oid, ZERO)
    }
    checks.append(
        Check("O'qituvchi balansi = ledger yig'indisi (reja bilan)", "mos" if not mismatched else mismatched,
              "mos" if not mismatched else mismatched, not mismatched)
    )  # fmt: skip
    farqli = {
        oid: (legacy.balans.get(oid, ZERO), new.balans.get(oid, ZERO))
        for oid in legacy.balans
        if legacy.balans.get(oid, ZERO) != new.balans.get(oid, ZERO)
    }
    checks.append(
        Check(
            "Balans eski `maosh` bilan mos" + ("" if tuzatish_qollandi else " (tuzatishsiz — ma'lumot)"),
            "mos" if not farqli else farqli,
            "mos" if not farqli else farqli,
            not farqli,
            majburiy=tuzatish_qollandi,
        )
    )  # fmt: skip
    for nomi, kutilgan in HUJJATDAGI_SONLAR.items():
        actual = getattr(legacy, nomi)
        checks.append(
            Check(f"Hujjatdagi son: {nomi}", kutilgan, actual, kutilgan == actual, majburiy=False)
        )
    return checks


# ---------------------------------------------------------------------------------------
# 5. Hisobot (shaxsiy ma'lumotsiz: o'quvchilar faqat ID bilan)
# ---------------------------------------------------------------------------------------
def som(value) -> str:
    if isinstance(value, Decimal):
        return f"{int(value):,}".replace(",", " ")
    if isinstance(value, dict):  # {o'qituvchi_id: (kutilgan, haqiqiy)}
        return "; ".join(f"#{key}: {som(a)} → {som(b)}" for key, (a, b) in value.items())
    return str(value)


def render_report(
    *,
    source: Path,
    source_hash: str,
    data: LegacyData,
    plan: Plan,
    checks: list[Check],
    mode: str,
    started: datetime,
) -> str:
    lines = [
        "# Eski ma'lumotni ko'chirish — solishtirish hisoboti",
        "",
        f"- Vaqt: {started.astimezone(TZ):%Y-%m-%d %H:%M} (Toshkent)",
        f"- Rejim: **{mode}**",
        f"- Manba: `{source.name}` (SHA-256: `{source_hash}`)",
        "",
        "## Holat",
    ]
    blocking = plan.issues.blocking
    if blocking:
        lines.append(
            f"**To'xtatilgan:** {len(blocking)} turdagi noaniqlik hal qilinmagan (pastga qarang)."
        )
    elif any(c.failed for c in checks):
        lines.append(
            "**Solishtirish mos kelmadi** — yuklash mumkin emas (pastdagi jadvalga qarang)."
        )
    else:
        lines.append("Noaniqlik yo'q, majburiy tekshiruvlar mos.")
    lines += [
        "",
        "## Solishtirish (eski ↔ yangi)",
        "",
        "| Tekshiruv | Eski | Yangi | Natija |",
        "|---|---|---|---|",
    ]
    for check in checks:
        mark = "✅" if check.ok else ("❌" if check.majburiy else "⚠️")
        lines.append(f"| {check.nomi} | {som(check.eski)} | {som(check.yangi)} | {mark} |")

    lines += ["", "## O'qituvchilar balansi", "",
              "| O'qituvchi | Eski `maosh` | Hisoblangan | Storno | To'langan | Hisob (ledger) | Farq | Tuzatish |",
              "|---|---|---|---|---|---|---|---|"]  # fmt: skip
    per: dict[int, dict[str, Decimal]] = defaultdict(lambda: defaultdict(lambda: ZERO))
    for row in plan.ledger:
        per[row.oqituvchi_id][row.turi] += row.summa
    for oqituvchi in data.oqituvchilar:
        t = per[oqituvchi.id]
        proposal = plan.tuzatish_taklifi.get(oqituvchi.id, ZERO)
        hisob = t["hisoblangan"] + t["storno"] + t["tolangan"]
        status = (
            "yozildi"
            if plan.tuzatish_qollandi and proposal
            else ("TASDIQ KUTILMOQDA" if proposal else "—")
        )
        lines.append(
            f"| #{oqituvchi.id} {oqituvchi.ism} | {som(oqituvchi.maosh)} | {som(t['hisoblangan'])} | "
            f"{som(t['storno'])} | {som(t['tolangan'])} | {som(hisob + t['tuzatish'])} | "
            f"{som(proposal)} | {status} |"
        )  # fmt: skip

    if blocking:
        lines += ["", "## Qo'lda hal qilish ro'yxati (blokirovka)", ""]
        for issue in blocking:
            lines.append(f"- **{issue.kod}** — {issue.xabar}")
            lines += [f"  - {obyekt}" for obyekt in issue.obyektlar[:50]]
            if len(issue.obyektlar) > 50:
                lines.append(f"  - … yana {len(issue.obyektlar) - 50} ta")
    if plan.issues.warnings:
        lines += ["", "## Ogohlantirishlar (tekshirib chiqing)", ""]
        for issue in plan.issues.warnings:
            lines.append(f"- **{issue.kod}** ({len(issue.obyektlar)} ta) — {issue.xabar}")
            lines += [f"  - {obyekt}" for obyekt in issue.obyektlar[:10]]
            if len(issue.obyektlar) > 10:
                lines.append(f"  - … yana {len(issue.obyektlar) - 10} ta")
    if plan.chegirma_farqi:
        sample = ", ".join(f"#{i}" for i in plan.chegirma_farqi[:30])
        lines += [
            "",
            "## Narx farqi (faqat ma'lumot, avtomatik o'zgartirilmadi)",
            "",
            f"{len(plan.chegirma_farqi)} ta o'quvchining eski `oylik_tulov` qiymati uning guruh narxiga "
            f"mos emas (BIZ-12). Kerak bo'lsa `Yozilish.chegirma` ni qo'lda belgilang. ID'lar: {sample}"
            + (" …" if len(plan.chegirma_farqi) > 30 else ""),
        ]
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------
# 6. Yuklash (Django kerak). Bitta tranzaksiya; solishtirish mos kelmasa — rollback.
# ---------------------------------------------------------------------------------------
def setup_django() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
    import django

    django.setup()


def pick_user(username: str | None):
    from django.contrib.auth import get_user_model

    User = get_user_model()  # noqa: N806
    if username:
        user = User.objects.filter(username=username).first()
        if user is None:
            raise MigrationError(f"Foydalanuvchi topilmadi: {username}")
        return user
    user = User.objects.filter(is_superuser=True).order_by("pk").first()
    if user is None:
        raise MigrationError(
            "To'lovlar 'qabul qilgan' foydalanuvchiga bog'lanadi. Avval "
            "`python manage.py createsuperuser` qiling yoki --foydalanuvchi bering."
        )
    return user


def db_totals() -> Totals:
    from django.db.models import Sum

    from apps.billing.models import Chiqim, MaoshOperatsiyasi, Tolov
    from apps.courses.models import Fan, Guruh, Yozilish
    from apps.students.models import Oquvchi
    from apps.teachers.models import Oqituvchi

    ledger = MaoshOperatsiyasi.objects
    by_turi = {
        row["turi"]: row["jami"]
        for row in ledger.values("turi").annotate(jami=Sum("summa")).order_by()
    }
    balans = {o.pk: ZERO for o in Oqituvchi.objects.only("pk")}
    for row in ledger.values("oqituvchi_id").annotate(jami=Sum("summa")).order_by():
        balans[row["oqituvchi_id"]] = row["jami"]
    return Totals(
        oquvchilar=Oquvchi.objects.count(),
        guruhlar=Guruh.objects.count(),
        fanlar=Fan.objects.count(),
        oqituvchilar=Oqituvchi.objects.count(),
        yozilishlar=Yozilish.objects.count(),
        tolovlar=Tolov.objects.count(),
        tolov_summa=Tolov.objects.aggregate(j=Sum("summa"))["j"] or ZERO,
        chiqimlar=Chiqim.objects.count(),
        chiqim_summa=Chiqim.objects.aggregate(j=Sum("summa"))["j"] or ZERO,
        ledger_turi={k: v or ZERO for k, v in by_turi.items()},
        balans=balans,
    )


def apply_plan(plan: Plan, legacy: Totals, *, user, now: datetime) -> tuple[Totals, list[Check]]:
    """Rejani BO'SH bazaga yozadi. Solishtirish buzilsa `MigrationError` — tranzaksiya qaytariladi."""
    from django.core.management.color import no_style
    from django.db import connection, transaction

    from apps.billing.models import Chiqim, MaoshOperatsiyasi, Tolov
    from apps.courses.models import Fan, Guruh, Yozilish
    from apps.students.models import Oquvchi
    from apps.teachers.models import Oqituvchi

    if plan.issues.blocking:
        raise MigrationError("Noaniq holatlar hal qilinmagan: yuklash mumkin emas.")
    for model in (Fan, Oqituvchi, Oquvchi, Guruh, Yozilish, Tolov, Chiqim, MaoshOperatsiyasi):
        if model.objects.exists():
            raise MigrationError(
                f"{model._meta.label} jadvali bo'sh emas: ko'chirish faqat BO'SH bazaga "
                "(yangi `migrate` dan keyin) qilinadi."
            )

    with transaction.atomic():
        Fan.objects.bulk_create([Fan(pk=f.id, nomi=f.nomi) for f in plan.fanlar])
        Oqituvchi.objects.bulk_create(
            [
                Oqituvchi(pk=o.id, ism=o.ism, telefon=o.telefon, foiz=o.foiz)
                for o in plan.oqituvchilar
            ]
        )
        Oquvchi.objects.bulk_create(
            [
                Oquvchi(
                    pk=o.id, ism=o.ism, familiya=o.familiya, manzil=o.manzil, maktab=o.maktab,
                    telefon=o.telefon, ota_onasi=o.ota_onasi, ota_ona_telefon=o.ota_ona_telefon,
                )
                for o in plan.oquvchilar
            ]
        )  # fmt: skip
        Guruh.objects.bulk_create(
            [
                Guruh(
                    pk=g.id, nomi=g.nomi, fan_id=g.fan_id, oqituvchi_id=g.oqituvchi_id,
                    daraja=g.daraja, narx=g.narx, kutish=g.kutish,
                )
                for g in plan.guruhlar
            ]
        )  # fmt: skip
        Yozilish.objects.bulk_create(
            [
                Yozilish(
                    oquvchi_id=y.oquvchi_id, guruh_id=y.guruh_id, boshlangan=y.boshlangan,
                    tugagan=y.tugagan, holat=y.holat,
                )
                for y in plan.yozilishlar
            ]
        )  # fmt: skip
        yozilish_pk = {
            (o, g): pk for pk, o, g in Yozilish.objects.values_list("pk", "oquvchi_id", "guruh_id")
        }
        tolov_pk: dict[int, Tolov] = {}
        for t in plan.tolovlar:
            tolov_pk[t.legacy_id] = Tolov.objects.create(
                yozilish_id=yozilish_pk[(t.oquvchi_id, t.guruh_id)],
                davr=t.davr,
                summa=t.summa,
                tolangan_vaqt=t.tolangan_vaqt,
                qabul_qilgan=user,
                izoh=t.izoh,
                bekor_qilingan=now if t.bekor else None,
                bekor_qilgan=user if t.bekor else None,
                bekor_sababi="Ko'chirishda takroriy deb topildi (buxgalter qarori)"
                if t.bekor
                else "",
            )
        chiqim_pk: dict[int, Chiqim] = {}
        for c in plan.chiqimlar:
            chiqim_pk[c.legacy_id] = Chiqim.objects.create(
                oqituvchi_id=c.oqituvchi_id, summa=c.summa, davr=c.davr, sana=c.sana, tolagan=user,
                izoh=f"Ko'chirildi: eski chiqim #{c.legacy_id}",
            )  # fmt: skip
        for row in plan.ledger:
            MaoshOperatsiyasi.objects.create(
                oqituvchi_id=row.oqituvchi_id,
                turi=row.turi,
                summa=row.summa,
                tolov=tolov_pk.get(row.tolov_legacy_id),
                chiqim=chiqim_pk.get(row.chiqim_legacy_id),
                davr=row.davr,
                izoh=row.izoh,
            )
        # PostgreSQL: aniq ID bilan yozilgan jadvallarning ketma-ketligini yangilash.
        for sql in connection.ops.sequence_reset_sql(no_style(), [Fan, Oqituvchi, Oquvchi, Guruh]):
            with connection.cursor() as cursor:
                cursor.execute(sql)

        actual = db_totals()
        checks = build_checks(
            legacy, actual, plan_totals(plan).balans, tuzatish_qollandi=plan.tuzatish_qollandi
        )
        failed = [c for c in checks if c.failed]
        if failed:
            raise MigrationError(
                "Solishtirish mos kelmadi, hammasi bekor qilindi: "
                + "; ".join(f"{c.nomi} (eski {c.eski}, yangi {c.yangi})" for c in failed)
            )
    return actual, checks


# ---------------------------------------------------------------------------------------
# 7. Buyruq qatori
# ---------------------------------------------------------------------------------------
def backup_legacy(source: Path, directory: Path) -> Path:
    """Eski bazaning zaxira nusxasi + SHA-256. Papka git'ga tushmaydi (ichida `*` ignor)."""
    directory.mkdir(parents=True, exist_ok=True)
    (directory / ".gitignore").write_text("*\n", encoding="utf-8")
    stamp = datetime.now(UTC).astimezone(TZ).strftime("%Y%m%d-%H%M%S")
    target = directory / f"{source.stem}-{stamp}{source.suffix or '.sqlite3'}"
    shutil.copy2(source, target)
    digest = sha256_of(target)
    if digest != sha256_of(source):
        raise MigrationError("Zaxira nusxa manbaga mos kelmadi (SHA-256).")
    (directory / f"{target.name}.sha256").write_text(f"{digest}  {target.name}\n", encoding="utf-8")
    return target


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Eski db.sqlite3 → yangi sxema (standart: faqat reja va hisobot)."
    )
    parser.add_argument("legacy_db", type=Path, help="eski db.sqlite3 yo'li (repoga qo'shilmaydi)")
    parser.add_argument("--qarorlar", type=Path, help="qo'lda hal qilish JSON fayli")
    parser.add_argument("--hisobot", type=Path, default=Path("tmp/migration/hisobot.md"))
    parser.add_argument(
        "--qarorlar-shablon", type=Path, default=Path("tmp/migration/qarorlar.shablon.json")
    )
    parser.add_argument("--apply", action="store_true", help="yangi bazaga yuklash (BO'SH baza)")
    parser.add_argument(
        "--foydalanuvchi", help="to'lov/chiqim egasi (standart: birinchi superuser)"
    )
    parser.add_argument("--zaxira-papka", type=Path, default=Path("backups/legacy"))
    parser.add_argument("--sana", help="ko'chirish sanasi YYYY-MM-DD (standart: bugun, Toshkent)")
    parser.add_argument(
        "--tuzatish-tasdiqlangan", action="store_true",
        help="buxgalter balans farqini tasdiqladi: har o'qituvchi uchun bitta 'tuzatish' yoziladi",
    )  # fmt: skip
    parser.add_argument("--tuzatish-izoh", default="", help="kim va qachon tasdiqlagani (majburiy)")
    args = parser.parse_args(argv)
    if args.tuzatish_tasdiqlangan and not args.tuzatish_izoh.strip():
        parser.error("--tuzatish-tasdiqlangan bilan --tuzatish-izoh (kim, qachon) majburiy.")
    return args


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run(args: argparse.Namespace) -> int:
    started = datetime.now(UTC)
    today = date.fromisoformat(args.sana) if args.sana else started.astimezone(TZ).date()
    data = read_legacy(args.legacy_db)
    source_hash = sha256_of(args.legacy_db)
    resolutions = Resolutions.load(args.qarorlar)
    plan = build_plan(
        data,
        default_rules(),
        resolutions,
        Options(today, bool(args.tuzatish_tasdiqlangan), args.tuzatish_izoh.strip()),
    )
    legacy = legacy_totals(data)
    new = plan_totals(plan)
    checks = build_checks(legacy, new, new.balans, tuzatish_qollandi=plan.tuzatish_qollandi)
    mode = "REJA (bazaga yozilmadi)"
    exit_code = EXIT_OK

    if plan.issues.blocking:
        _write(
            args.qarorlar_shablon,
            json.dumps(plan.issues.resolution_template(), ensure_ascii=False, indent=2) + "\n",
        )
        exit_code = EXIT_MANUAL
    elif any(c.failed for c in checks):
        exit_code = EXIT_ERROR
    elif args.apply:
        setup_django()
        backup = backup_legacy(args.legacy_db, args.zaxira_papka)
        print(f"Zaxira nusxa: {backup}")
        user = pick_user(args.foydalanuvchi)
        new_totals, checks = apply_plan(plan, legacy, user=user, now=started)
        mode = "YUKLANDI (yangi baza bilan solishtirildi)"
        print(f"Yuklandi: {new_totals.tolovlar} to'lov, {new_totals.chiqimlar} chiqim, "
              f"{new_totals.oquvchilar} o'quvchi.")  # fmt: skip

    report = render_report(
        source=args.legacy_db, source_hash=source_hash, data=data, plan=plan,
        checks=checks, mode=mode, started=started,
    )  # fmt: skip
    _write(args.hisobot, report)
    print(f"Hisobot: {args.hisobot}")
    if exit_code == EXIT_MANUAL:
        print(
            f"Noaniq holatlar: {len(plan.issues.blocking)} tur. Shablon: {args.qarorlar_shablon} — "
            "to'ldirib --qarorlar bilan qayta ishga tushiring."
        )
    elif exit_code == EXIT_ERROR:
        print("Solishtirish mos kelmadi — hisobotga qarang.")
    elif plan.tuzatish_taklifi and not plan.tuzatish_qollandi:
        print("Diqqat: balans farqi bor (BIZ-04). Buxgalter tasdiqlamaguncha tuzatish yozilmaydi.")
    return exit_code


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        return run(parse_args(argv))
    except MigrationError as exc:
        print(f"XATO: {exc}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
