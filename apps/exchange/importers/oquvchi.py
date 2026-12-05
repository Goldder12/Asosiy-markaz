"""O'quvchilarni import qilish. Kalit: ism + familiya + telefon (aka-uka bir telefonli).

Mavjud o'quvchi (kalit mos) fayl qiymatlari bilan yangilanadi, yo'q bo'lsa yaratiladi. Fayldagi
bo'lmagan o'quvchilarga tegilmaydi. Guruhga yozilish bu yerda o'zgarmaydi.
"""

from __future__ import annotations

from collections import defaultdict

from apps.students.models import Oquvchi

from ..columns import OQUVCHI_COLUMNS, OQUVCHI_READONLY
from ..permissions import IMPORT_STUDENT_ROLES
from ..registry import register_importer
from ..repositories import OquvchiImportRepository
from .base import BaseImporter, ImportReport, ParsedRow, Plan
from .fields import HOLAT_CHOICES, RowValues

UPDATABLE = ("maktab", "manzil", "ota_onasi", "ota_ona_telefon", "holat")


def norm_name(value: str) -> str:
    return " ".join((value or "").casefold().split())


@register_importer("oquvchi")
class OquvchiImporter(BaseImporter):
    name = "oquvchi"
    title = "O'quvchilar"
    columns = OQUVCHI_COLUMNS
    readonly_columns = OQUVCHI_READONLY
    allowed_roles = IMPORT_STUDENT_ROLES
    template_filename = "oquvchi_shablon.xlsx"
    success_url_name = "students:list"

    @staticmethod
    def default_repository():
        return OquvchiImportRepository()

    def parse_row(self, v: RowValues) -> dict:
        return {
            "ism": v.text("ism", required=True, max_length=100),
            "familiya": v.text("familiya", required=True, max_length=100),
            "telefon": v.phone("telefon", required=True),
            "maktab": v.text("maktab", required=True, max_length=200),
            "manzil": v.text("manzil", max_length=1000),
            "ota_onasi": v.text("ota_onasi", max_length=200) or None,
            "ota_ona_telefon": v.phone("ota_ona_telefon"),
            "holat": v.choice("holat", HOLAT_CHOICES, hint="Faol yoki Arxivda"),
        }

    def row_key(self, data: dict) -> tuple:
        return (norm_name(data["ism"]), norm_name(data["familiya"]), data["telefon"])

    def plan(self, rows: list[ParsedRow], report: ImportReport) -> Plan:
        existing = defaultdict(list)
        for obj in self.repository.all():
            existing[(norm_name(obj.ism), norm_name(obj.familiya), obj.telefon)].append(obj)

        plan = Plan(update_fields=list(UPDATABLE))
        for row in rows:
            matches = existing.get(self.row_key(row.data), [])
            if len(matches) > 1:
                report.add_error(
                    row.row,
                    f"Bazada {len(matches)} ta bir xil o'quvchi bor — qaysi birini yangilashni "
                    "aniqlab bo'lmadi. Avval takrorlarni birlashtiring.",
                )
            elif not matches:
                data = {**row.data, "holat": row.data["holat"] or Oquvchi.Holat.FAOL}
                plan.creates.append(Oquvchi(**data))
            elif self._update(matches[0], row.data):
                plan.updates.append(matches[0])
            else:
                plan.unchanged += 1
        return plan

    @staticmethod
    def _update(obj: Oquvchi, data: dict) -> bool:
        changed = False
        for name in UPDATABLE:
            value = data[name]
            if name == "holat" and value is None:
                continue  # bo'sh «Holat» — mavjud holat saqlanadi
            if getattr(obj, name) != value:
                setattr(obj, name, value)
                changed = True
        return changed
