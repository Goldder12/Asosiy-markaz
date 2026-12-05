"""Eksport datasetlari (ARC-02): bitta eksport turi = bitta klass. `if/elif` yo'q.

Dataset faqat MA'LUMOT beradi (`headers`, `rows()`); fayl formatini (XLSX/CSV) `TabularExporter`
tanlaydi. Yangi dataset qo'shish: shu papkaga yangi klass/modul — boshqa fayllarga tegilmaydi.
Sarlavhalar importerlar bilan bir manbadan (`columns.py`) — round-trip kafolati (BUG-04).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date

from django.utils import timezone

from apps.core.clock import SystemClock
from apps.core.periods import Period
from apps.courses.models import Guruh

from ..columns import (
    ARXIV,
    FAOL,
    GURUH_COLUMNS,
    GURUH_READONLY,
    HA,
    MAOSH_HEADERS,
    OQITUVCHI_COLUMNS,
    OQUVCHI_COLUMNS,
    OQUVCHI_READONLY,
    STATISTIKA_HEADERS,
    TOLOV_HEADERS,
    YOQ,
)
from ..permissions import (
    EXPORT_FINANCE_ROLES,
    EXPORT_PERSONAL_ROLES,
    EXPORT_TEACHER_ROLES,
)
from ..registry import register_dataset
from ..repositories import ExportRepository


def _holat(faol: bool) -> str:
    return FAOL if faol else ARXIV


def _local(moment) -> str:
    """Aware vaqt → Toshkent vaqti, matn (Excel timezone'li vaqtni yoza olmaydi; BIZ-14)."""
    return timezone.localtime(moment).strftime("%Y-%m-%d %H:%M") if moment else ""


class BaseDataset:
    """Umumiy qism: filtrlar, repository, soat."""

    title: str
    headers: Sequence[str]
    stem: str
    description = ""
    allowed_roles: tuple[str, ...] = EXPORT_PERSONAL_ROLES
    filter_fields: tuple[str, ...] = ()  # "dan", "gacha", "davr", "q" — sahifada ko'rsatiladi

    def __init__(self, filters: Mapping | None = None, repository=None, clock=None):
        self.filters = dict(filters or {})
        self.repository = repository or ExportRepository()
        self.clock = clock or SystemClock()

    @property
    def filename_stem(self) -> str:
        return f"{self.stem}-{self.clock.today():%Y-%m-%d}"

    def rows(self) -> Iterable[Sequence[object]]:
        raise NotImplementedError


@register_dataset("oquvchi")
class OquvchiDataset(BaseDataset):
    title = "O'quvchilar"
    description = "Barcha o'quvchilar (arxivdagilari ham), guruhlari bilan. Qayta import mumkin."
    stem = "oquvchilar"
    headers = [c.header for c in (*OQUVCHI_COLUMNS, *OQUVCHI_READONLY)]
    allowed_roles = EXPORT_PERSONAL_ROLES

    def rows(self):
        for o in self.repository.oquvchilar():
            guruhlar = "; ".join(y.guruh.nomi for y in o.ochiq_yozilishlar)
            yield (
                o.ism, o.familiya, o.telefon, o.maktab, o.manzil, o.ota_onasi or "",
                o.ota_ona_telefon or "", FAOL if o.holat == "faol" else ARXIV, guruhlar,
            )  # fmt: skip


@register_dataset("oqituvchi")
class OqituvchiDataset(BaseDataset):
    title = "O'qituvchilar"
    description = "O'qituvchilar: ism, telefon, foiz, holat (balans/maosh kiritilmaydi)."
    stem = "oqituvchilar"
    headers = [c.header for c in OQITUVCHI_COLUMNS]
    allowed_roles = EXPORT_TEACHER_ROLES

    def rows(self):
        for t in self.repository.oqituvchilar():
            yield (t.ism, t.telefon, t.foiz, _holat(t.faol))


@register_dataset("guruh")
class GuruhDataset(BaseDataset):
    title = "Guruhlar"
    description = "Guruhlar: fan, o'qituvchi, daraja, narx. Qayta import qilish mumkin."
    stem = "guruhlar"
    headers = [c.header for c in (*GURUH_COLUMNS, *GURUH_READONLY)]
    allowed_roles = EXPORT_PERSONAL_ROLES

    def rows(self):
        daraja = dict(Guruh.Daraja.choices)
        for g in self.repository.guruhlar():
            yield (
                g.nomi, g.fan.nomi, g.oqituvchi.ism, daraja[g.daraja], g.narx,
                HA if g.kutish else YOQ, _holat(g.faol), g.oquvchilar_soni,
            )  # fmt: skip


class _TolovRows(BaseDataset):
    headers = TOLOV_HEADERS
    allowed_roles = EXPORT_FINANCE_ROLES

    def queryset(self):
        raise NotImplementedError

    def rows(self):
        for t in self.queryset().iterator(chunk_size=500):
            o = t.yozilish.oquvchi
            g = t.yozilish.guruh
            yield (
                t.pk, o.full_name, o.telefon, g.nomi, g.fan.nomi, g.oqituvchi.ism,
                str(Period.from_date(t.davr)), t.summa, _local(t.tolangan_vaqt),
                t.qabul_qilgan.get_username(),
                "Bekor qilingan" if t.is_cancelled else "Amaldagi", t.izoh,
            )  # fmt: skip


@register_dataset("tolov")
class TolovDataset(_TolovRows):
    title = "To'lovlar"
    description = "To'lovlar tarixi (bekor qilinganlari ham). Sana, oy, qidiruv bo'yicha."
    stem = "tolovlar"
    filter_fields = ("dan", "gacha", "davr", "q")

    def queryset(self):
        davr = self.filters.get("davr")
        return self.repository.tolovlar(
            dan=self.filters.get("dan"),
            gacha=self.filters.get("gacha"),
            davr=davr.first_day() if isinstance(davr, Period) else davr,
            query=self.filters.get("q") or "",
        )


@register_dataset("bugun")
class BugunDataset(_TolovRows):
    title = "Bugungi to'lovlar"
    description = "Bugun (Toshkent vaqti) qabul qilingan to'lovlar; familiya/ism bo'yicha qidirish."
    stem = "bugungi-tolovlar"
    filter_fields = ("q",)

    def queryset(self):
        bugun: date = self.clock.today()
        return self.repository.tolovlar(dan=bugun, gacha=bugun, query=self.filters.get("q") or "")


@register_dataset("statistika")
class StatistikaDataset(BaseDataset):
    title = "Statistika"
    description = "Tushum: oy × fan × guruh bo'yicha (bekor qilinmagan to'lovlar)."
    stem = "statistika"
    headers = STATISTIKA_HEADERS
    allowed_roles = EXPORT_FINANCE_ROLES
    filter_fields = ("dan_oy", "gacha_oy")

    def rows(self):
        from apps.reports.selectors import RevenueSelector, default_range

        dan, gacha = default_range(self.clock.today())
        dan = _period(self.filters.get("dan_oy")) or dan
        gacha = _period(self.filters.get("gacha_oy")) or gacha
        for r in RevenueSelector().monthly_by_group(dan, gacha):
            yield (str(r.davr), r.fan, r.guruh, r.soni, r.jami)


@register_dataset("maosh")
class MaoshDataset(BaseDataset):
    title = "Maosh hisoboti"
    description = "Maosh (ledger): oy bo'yicha hisoblangan / to'langan / tuzatish / jami."
    stem = "maosh-hisoboti"
    headers = MAOSH_HEADERS
    allowed_roles = EXPORT_FINANCE_ROLES

    def rows(self):
        for r in self.repository.maosh_oylik():
            yield (
                str(Period.from_date(r["davr"])), r["oqituvchi__ism"], r["hisoblangan"] or 0,
                -(r["tolangan"] or 0), r["tuzatish"] or 0, r["jami"] or 0,
            )  # fmt: skip


def _period(value) -> Period | None:
    if isinstance(value, Period):
        return value
    if isinstance(value, date):
        return Period.from_date(value)
    return None
