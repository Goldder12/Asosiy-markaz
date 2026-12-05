"""Import/eksport uchun ORM so'rovlari (ARC-05: ORM faqat repository'larda).

Importerlar konstruktor orqali repository oladi (DIP) — testda soxta (fake) bilan almashtiriladi.
Ommaviy yozish: `bulk_create` / `bulk_update` (PERF-03); o'qish: `select_related` /
`prefetch` (PERF-02).
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

from django.db import IntegrityError, transaction
from django.db.models import Prefetch, Q, Sum
from django.utils import timezone

from apps.billing.models import MaoshOperatsiyasi
from apps.billing.repositories import TolovRepository
from apps.core.exceptions import DomainError
from apps.courses.models import Fan, Guruh, Yozilish
from apps.courses.repositories import OPEN_HOLATLAR, GuruhRepository
from apps.students.models import Oquvchi
from apps.students.repositories import OquvchiRepository
from apps.teachers.models import Oqituvchi
from apps.teachers.repositories import OqituvchiRepository

BATCH_SIZE = 500
Turi = MaoshOperatsiyasi.Turi


class ImportConflict(DomainError):
    """Yozishda baza cheklovi buzildi (masalan, parallel o'zgarish) — hech narsa yozilmaydi."""

    default_message = (
        "Ma'lumot import vaqtida o'zgardi yoki cheklovga zid keldi. Hech narsa saqlanmadi — "
        "faylni qaytadan yuklang."
    )


# --- Eksport ---------------------------------------------------------------------------------
class ExportRepository:
    """Datasetlar uchun faqat O'QIYDIGAN so'rovlar."""

    def oquvchilar(self):
        """Ochiq yozilishlar (guruhlar) bitta qo'shimcha so'rovda — N+1 yo'q."""
        ochiq = Yozilish.objects.filter(holat__in=OPEN_HOLATLAR).select_related("guruh")
        prefetch = Prefetch(
            "yozilishlar", queryset=ochiq.order_by("guruh__nomi"), to_attr="ochiq_yozilishlar"
        )
        return OquvchiRepository().queryset().prefetch_related(prefetch)

    def oqituvchilar(self):
        return OqituvchiRepository().queryset()

    def guruhlar(self):
        return GuruhRepository().queryset()  # fan, o'qituvchi JOIN + faol o'quvchilar soni

    def tolovlar(
        self, *, dan: date | None = None, gacha: date | None = None, davr: date | None = None,
        query: str = "",
    ):  # fmt: skip
        repo = TolovRepository()
        queryset = repo.queryset()
        if davr is not None:
            queryset = repo.filter_by_davr(queryset, davr)
        queryset = repo.between(queryset, dan, gacha)  # ikkala chegara kiradi (BUG-10)
        return repo.search(queryset, query)  # familiya/ism/telefon (BUG-02)

    def maosh_oylik(self):
        """Ledger: o'qituvchi × oy bo'yicha hisoblangan / to'langan / tuzatish / jami."""
        return (
            MaoshOperatsiyasi.objects.values("davr", "oqituvchi__ism")
            .annotate(
                hisoblangan=Sum("summa", filter=Q(turi=Turi.HISOBLANGAN)),
                tolangan=Sum("summa", filter=Q(turi=Turi.TOLANGAN)),
                tuzatish=Sum("summa", filter=Q(turi__in=[Turi.STORNO, Turi.TUZATISH])),
                jami=Sum("summa"),
            )
            .order_by("davr", "oqituvchi__ism")
        )


# --- Import ----------------------------------------------------------------------------------
class _BulkRepository:
    model = None
    select = ()

    def atomic(self):
        return transaction.atomic()

    def all(self) -> list:
        queryset = self.model.objects.all()
        if self.select:
            queryset = queryset.select_related(*self.select)
        return list(queryset)

    def bulk_create(self, objs: Iterable) -> None:
        objs = list(objs)
        if not objs:
            return
        try:
            with transaction.atomic():
                self.model.objects.bulk_create(objs, batch_size=BATCH_SIZE)
        except IntegrityError as exc:
            raise ImportConflict() from exc

    def bulk_update(self, objs: Iterable, fields: list[str]) -> None:
        objs = list(objs)
        if not objs:
            return
        now = timezone.now()
        for obj in objs:  # bulk_update `auto_now` ni yangilamaydi
            obj.updated_at = now
        try:
            with transaction.atomic():
                self.model.objects.bulk_update(objs, [*fields, "updated_at"], batch_size=BATCH_SIZE)
        except IntegrityError as exc:
            raise ImportConflict() from exc


class OquvchiImportRepository(_BulkRepository):
    model = Oquvchi


class OqituvchiImportRepository(_BulkRepository):
    model = Oqituvchi


class GuruhImportRepository(_BulkRepository):
    model = Guruh
    select = ("fan", "oqituvchi")

    def fanlar(self) -> list[Fan]:
        return list(Fan.objects.all())

    def oqituvchilar(self) -> list[Oqituvchi]:
        return list(Oqituvchi.objects.all())

    def with_open_enrollments(self, guruh_ids: Iterable[int]) -> set[int]:
        """Faol/to'xtatilgan o'quvchisi bor guruhlar (ularni arxivlab bo'lmaydi)."""
        return set(
            Yozilish.objects.filter(guruh_id__in=list(guruh_ids), holat__in=OPEN_HOLATLAR)
            .values_list("guruh_id", flat=True)
            .distinct()
        )
