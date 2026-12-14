"""Guruhlarni import qilish (BUG-04: eksport bilan BIR XIL ustunlar). Kalit: guruh nomi.

- Fan va o'qituvchi NOM bo'yicha topiladi va oldindan mavjud bo'lishi shart (jimgina yaratilmaydi).
- O'quvchilar ro'yxati import qilinmaydi: guruhdagi yozilishlarga tegilmaydi (BIZ-07 — hech kim
  jimgina yo'qolmaydi). Yozilish — «Guruhlar» sahifasida.
- Arxivdagi o'qituvchi tayinlanmaydi; o'quvchisi bor guruhni arxivlab bo'lmaydi
  (GuruhService qoidalari).
"""

from __future__ import annotations

from apps.courses.models import Guruh

from ..columns import GURUH_COLUMNS, GURUH_READONLY
from ..permissions import IMPORT_GROUP_ROLES
from ..registry import register_importer
from ..repositories import GuruhImportRepository
from .base import BaseImporter, ImportReport, ParsedRow, Plan
from .fields import HOLAT_CHOICES, RowValues
from .oquvchi import norm_name

DARAJA_CHOICES = {"katta": "katta", "orta": "orta", "kichik": "kichik"}
UPDATABLE = ("fan", "oqituvchi", "daraja", "narx", "kutish", "faol")


@register_importer("guruh")
class GuruhImporter(BaseImporter):
    name = "guruh"
    title = "Guruhlar"
    columns = GURUH_COLUMNS
    readonly_columns = GURUH_READONLY
    allowed_roles = IMPORT_GROUP_ROLES
    template_filename = "guruh_shablon.xlsx"
    success_url_name = "courses:guruh_list"

    @staticmethod
    def default_repository():
        return GuruhImportRepository()

    def parse_row(self, v: RowValues) -> dict:
        holat = v.choice("holat", HOLAT_CHOICES, hint="Faol yoki Arxivda")
        return {
            "nomi": v.text("nomi", required=True, max_length=100),
            "fan": v.text("fan", required=True, max_length=100),
            "oqituvchi": v.text("oqituvchi", required=True, max_length=100),
            "daraja": v.choice(
                "daraja", DARAJA_CHOICES, hint="Katta, O'rta yoki Kichik", required=True
            ),
            "narx": v.money("narx", required=True),
            "kutish": bool(v.boolean("kutish")),  # bo'sh → Yo'q
            "faol": None if holat is None else holat == "faol",
        }

    def row_key(self, data: dict) -> tuple:
        return (norm_name(data["nomi"]),)

    def plan(self, rows: list[ParsedRow], report: ImportReport) -> Plan:
        guruhlar = {norm_name(g.nomi): g for g in self.repository.all()}
        fanlar = {norm_name(f.nomi): f for f in self.repository.fanlar()}
        oqituvchilar: dict[str, list] = {}
        for oqituvchi in self.repository.oqituvchilar():
            oqituvchilar.setdefault(norm_name(oqituvchi.ism), []).append(oqituvchi)

        # Arxivlanayotgan mavjud guruhlar: o'quvchisi borlari rad etiladi (bitta so'rov)
        arxivlanadigan = []
        for row in rows:
            guruh = guruhlar.get(self.row_key(row.data)[0])
            if guruh is not None and guruh.faol and row.data["faol"] is False:
                arxivlanadigan.append(guruh.pk)
        band = self.repository.with_open_enrollments(arxivlanadigan) if arxivlanadigan else set()

        plan = Plan(update_fields=list(UPDATABLE))
        for row in rows:
            data = row.data
            guruh = guruhlar.get(self.row_key(data)[0])
            fan = fanlar.get(norm_name(data["fan"]))
            if fan is None:
                report.add_error(
                    row.row, f"«Fan»: «{data['fan']}» nomli fan topilmadi — avval fanni qo'shing."
                )
            oqituvchi = self._find_teacher(row, data, guruh, oqituvchilar, report)
            if fan is None or oqituvchi is None:
                continue
            faol = data["faol"]
            if guruh is None:
                faol = True if faol is None else faol
                if not self._teacher_ok(row, oqituvchi, report):
                    continue
                plan.creates.append(
                    Guruh(
                        nomi=data["nomi"],
                        fan=fan,
                        oqituvchi=oqituvchi,
                        daraja=data["daraja"],
                        narx=data["narx"],
                        kutish=data["kutish"],
                        faol=faol,
                    )  # fmt: skip
                )
                continue
            faol = guruh.faol if faol is None else faol
            if oqituvchi.pk != guruh.oqituvchi_id and not self._teacher_ok(row, oqituvchi, report):
                continue
            if faol and not guruh.faol and not self._teacher_ok(row, oqituvchi, report):
                continue
            if not faol and guruh.faol and guruh.pk in band:
                report.add_error(
                    row.row,
                    f"«{guruh.nomi}» guruhida o'quvchilar bor — avval ularni guruhdan chiqaring, "
                    "keyin arxivlang.",
                )
                continue
            if self._update(guruh, fan, oqituvchi, data, faol):
                plan.updates.append(guruh)
            else:
                plan.unchanged += 1
        return plan

    @staticmethod
    def _find_teacher(row, data, guruh, oqituvchilar, report):
        key = norm_name(data["oqituvchi"])
        matches = oqituvchilar.get(key, [])
        if guruh is not None and norm_name(guruh.oqituvchi.ism) == key:
            return guruh.oqituvchi  # o'zgarmagan o'qituvchi: bir xil ismlilar chalkashtirmaydi
        if not matches:
            report.add_error(
                row.row,
                f"«O'qituvchi»: «{data['oqituvchi']}» topilmadi — avval o'qituvchini qo'shing.",
            )
            return None
        if len(matches) > 1:
            report.add_error(
                row.row,
                f"«O'qituvchi»: «{data['oqituvchi']}» nomli {len(matches)} ta o'qituvchi bor.",
            )
            return None
        return matches[0]

    @staticmethod
    def _teacher_ok(row, oqituvchi, report) -> bool:
        if oqituvchi.faol:
            return True
        report.add_error(
            row.row,
            f"«O'qituvchi»: «{oqituvchi.ism}» arxivda — faol o'qituvchi tanlang "
            "yoki uni arxivdan qaytaring.",
        )
        return False

    @staticmethod
    def _update(guruh: Guruh, fan, oqituvchi, data: dict, faol: bool) -> bool:
        new = {
            "fan": fan, "oqituvchi": oqituvchi, "daraja": data["daraja"], "narx": data["narx"],
            "kutish": data["kutish"], "faol": faol,
        }  # fmt: skip
        changed = False
        for name, value in new.items():
            current = getattr(guruh, name)
            if current != value:
                setattr(guruh, name, value)
                changed = True
        return changed
