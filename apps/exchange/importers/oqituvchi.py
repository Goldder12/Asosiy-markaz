"""O'qituvchilarni import qilish. Kalit: ism + telefon.

BIZ-03: maosh/balans ustuni importda YO'Q — balans faqat ledger (to'lov/maosh xizmatlari) orqali
o'zgaradi. Faqat ism, telefon, foiz va holat yoziladi.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from apps.teachers.models import Oqituvchi

from ..columns import OQITUVCHI_COLUMNS
from ..permissions import IMPORT_TEACHER_ROLES
from ..registry import register_importer
from ..repositories import OqituvchiImportRepository
from .base import BaseImporter, ImportReport, ParsedRow, Plan
from .fields import HOLAT_CHOICES, RowValues
from .oquvchi import norm_name

UPDATABLE = ("foiz", "faol")


@register_importer("oqituvchi")
class OqituvchiImporter(BaseImporter):
    name = "oqituvchi"
    title = "O'qituvchilar"
    columns = OQITUVCHI_COLUMNS
    allowed_roles = IMPORT_TEACHER_ROLES
    template_filename = "oqituvchi_shablon.xlsx"
    success_url_name = "teachers:list"

    @staticmethod
    def default_repository():
        return OqituvchiImportRepository()

    def parse_row(self, v: RowValues) -> dict:
        holat = v.choice("holat", HOLAT_CHOICES, hint="Faol yoki Arxivda")
        return {
            "ism": v.text("ism", required=True, max_length=100),
            "telefon": v.phone("telefon", required=True),
            "foiz": v.percent("foiz"),  # bo'sh → None: yangi uchun 0, mavjud uchun o'zgarmaydi
            "faol": None if holat is None else holat == "faol",
        }

    def row_key(self, data: dict) -> tuple:
        return (norm_name(data["ism"]), data["telefon"])

    def plan(self, rows: list[ParsedRow], report: ImportReport) -> Plan:
        existing = defaultdict(list)
        for obj in self.repository.all():
            existing[(norm_name(obj.ism), obj.telefon)].append(obj)

        plan = Plan(update_fields=list(UPDATABLE))
        for row in rows:
            data = row.data
            matches = existing.get(self.row_key(data), [])
            if len(matches) > 1:
                report.add_error(
                    row.row,
                    f"Bazada {len(matches)} ta bir xil o'qituvchi bor — "
                    "yangilashni aniqlab bo'lmadi.",
                )
            elif not matches:
                plan.creates.append(
                    Oqituvchi(
                        ism=data["ism"],
                        telefon=data["telefon"],
                        foiz=data["foiz"] if data["foiz"] is not None else Decimal(0),
                        faol=True if data["faol"] is None else data["faol"],
                    )
                )
            elif self._update(matches[0], data):
                plan.updates.append(matches[0])
            else:
                plan.unchanged += 1
        return plan

    @staticmethod
    def _update(obj: Oqituvchi, data: dict) -> bool:
        changed = False
        for name in UPDATABLE:
            value = data[name]
            if value is None:
                continue
            if getattr(obj, name) != value:
                setattr(obj, name, value)
                changed = True
        return changed
