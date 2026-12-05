"""Billing uchun ORM so'rovlari (faqat shu yerda). Servislar `interfaces.py` ga tayanadi."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Count, Q, QuerySet, Sum
from django.utils import timezone

from apps.core.periods import Period
from apps.core.search import search_queryset
from apps.courses.models import Yozilish
from apps.teachers.models import Oqituvchi

from .exceptions import DuplicatePayment
from .models import AuditJurnali, Chiqim, MaoshOperatsiyasi, Tolov

FAOL = "faol"
BEKOR = "bekor"
HAMMASI = "hammasi"

ZERO = Decimal(0)
Turi = MaoshOperatsiyasi.Turi


def _money(value) -> Decimal:
    return ZERO if value is None else value


class TolovRepository:
    SELECT = (
        "yozilish__oquvchi",
        "yozilish__guruh__fan",
        "yozilish__guruh__oqituvchi",
        "qabul_qilgan",
    )

    # -- o'qish
    def queryset(self) -> QuerySet[Tolov]:
        """JOIN bilan (PERF-02); doim aniq tartibda: eng yangisi birinchi, pk."""
        return Tolov.objects.select_related(*self.SELECT).order_by("-tolangan_vaqt", "-pk")

    def filter_by_holat(self, queryset: QuerySet[Tolov], holat: str) -> QuerySet[Tolov]:
        if holat == FAOL:
            return queryset.filter(bekor_qilingan__isnull=True)
        if holat == BEKOR:
            return queryset.filter(bekor_qilingan__isnull=False)
        return queryset

    def for_period(self, davr: date) -> QuerySet[Tolov]:
        return self.queryset().filter(davr=davr)

    def filter_by_davr(self, queryset: QuerySet[Tolov], davr: date) -> QuerySet[Tolov]:
        return queryset.filter(davr=davr)

    def filter_by_guruh(self, queryset: QuerySet[Tolov], guruh_id: int) -> QuerySet[Tolov]:
        return queryset.filter(yozilish__guruh_id=guruh_id)

    def for_yozilish(self, queryset: QuerySet[Tolov], yozilish: Yozilish) -> QuerySet[Tolov]:
        return queryset.filter(yozilish=yozilish)

    def between(
        self, queryset: QuerySet[Tolov], dan: date | None, gacha: date | None
    ) -> QuerySet[Tolov]:
        """To'langan SANA bo'yicha, ikkala chegara KIRADI (BUG-10).

        `gacha` kunining oxirigacha: [dan 00:00, gacha+1 kun 00:00) — mahalliy vaqt zonasida.
        """
        tz = timezone.get_current_timezone()
        if dan is not None:
            start = timezone.make_aware(datetime.combine(dan, time.min), tz)
            queryset = queryset.filter(tolangan_vaqt__gte=start)
        if gacha is not None:
            end = timezone.make_aware(datetime.combine(gacha + timedelta(days=1), time.min), tz)
            queryset = queryset.filter(tolangan_vaqt__lt=end)
        return queryset

    def search(self, queryset: QuerySet[Tolov], query: str) -> QuerySet[Tolov]:
        """Familiya/ism bo'yicha (BUG-02: `oquvchi__familiya__icontains`) va telefon bo'yicha."""
        return search_queryset(
            queryset,
            query,
            fields=("yozilish__oquvchi__ism", "yozilish__oquvchi__familiya"),
            phone_fields=("yozilish__oquvchi__telefon",),
        )

    def total(self, queryset: QuerySet[Tolov]) -> dict:
        """Amaldagi (bekor qilinmagan) to'lovlar soni va yig'indisi."""
        result = queryset.filter(bekor_qilingan__isnull=True).aggregate(
            jami=Sum("summa"), soni=Count("pk")
        )
        return {"jami": _money(result["jami"]), "soni": int(result["soni"] or 0)}

    def exists_active(self, yozilish, davr: date) -> bool:
        return Tolov.objects.filter(
            yozilish=yozilish, davr=davr, bekor_qilingan__isnull=True
        ).exists()

    def get_yozilish(self, pk: int) -> Yozilish | None:
        return (
            Yozilish.objects.select_related("oquvchi", "guruh__fan", "guruh__oqituvchi")
            .filter(pk=pk)
            .first()
        )

    # -- yozish
    def add(self, **fields) -> Tolov:
        """Poyga holatida (ikki kassir bir vaqtda) UNIQUE cheklov `DuplicatePayment` ga aylanadi."""
        try:
            with transaction.atomic():
                return Tolov.objects.create(**fields)
        except IntegrityError:
            if self.exists_active(fields.get("yozilish"), fields.get("davr")):
                raise DuplicatePayment(Period.from_date(fields["davr"])) from None
            raise

    def lock(self, pk: int) -> Tolov | None:
        """Faqat shu qatorni qulflaydi (`of=self`): bog'langan jadvallar qulflanmaydi."""
        return Tolov.objects.select_for_update(of=("self",)).filter(pk=pk).first()

    def mark_cancelled(self, tolov: Tolov, when: datetime, by, sabab: str) -> None:
        tolov.bekor_qilingan = when
        tolov.bekor_qilgan = by
        tolov.bekor_sababi = sabab
        tolov.save(update_fields=["bekor_qilingan", "bekor_qilgan", "bekor_sababi", "updated_at"])


class LedgerRepository:
    # -- o'qish
    def balance(self, oqituvchi) -> Decimal:
        total = MaoshOperatsiyasi.objects.filter(oqituvchi=oqituvchi).aggregate(total=Sum("summa"))[
            "total"
        ]
        return _money(total)

    def rows_for_tolov(self, tolov: Tolov) -> list[MaoshOperatsiyasi]:
        return list(MaoshOperatsiyasi.objects.filter(tolov=tolov).order_by("pk"))

    def queryset_for(self, oqituvchi) -> QuerySet[MaoshOperatsiyasi]:
        """Sahifadagi jurnal: aniq tartib (yangisi birinchi), N+1 yo'q."""
        return (
            MaoshOperatsiyasi.objects.filter(oqituvchi=oqituvchi)
            .select_related("tolov__yozilish__oquvchi", "tolov__yozilish__guruh", "chiqim")
            .order_by("-created_at", "-pk")
        )

    def totals(self, oqituvchi) -> dict[str, Decimal]:
        """Hisoblangan / to'langan / tuzatishlar / qoldiq — bitta so'rovda."""
        result = MaoshOperatsiyasi.objects.filter(oqituvchi=oqituvchi).aggregate(
            hisoblangan=Sum("summa", filter=Q(turi=Turi.HISOBLANGAN)),
            tolangan=Sum("summa", filter=Q(turi=Turi.TOLANGAN)),
            tuzatish=Sum("summa", filter=Q(turi__in=[Turi.STORNO, Turi.TUZATISH])),
            balans=Sum("summa"),
        )
        return {name: _money(value) for name, value in result.items()}

    def monthly(self, oqituvchi) -> list[dict]:
        """Oy (davr) bo'yicha: hisoblangan, to'langan (musbat), tuzatish va jami."""
        rows = (
            MaoshOperatsiyasi.objects.filter(oqituvchi=oqituvchi)
            .values("davr")
            .annotate(
                hisoblangan=Sum("summa", filter=Q(turi=Turi.HISOBLANGAN)),
                tolangan=Sum("summa", filter=Q(turi=Turi.TOLANGAN)),
                tuzatish=Sum("summa", filter=Q(turi__in=[Turi.STORNO, Turi.TUZATISH])),
                jami=Sum("summa"),
            )
            .order_by("-davr")
        )
        return [
            {
                "davr": row["davr"],
                "hisoblangan": _money(row["hisoblangan"]),
                "tolangan": -_money(row["tolangan"]),  # jurnalda manfiy; ko'rsatishda musbat
                "tuzatish": _money(row["tuzatish"]),
                "jami": _money(row["jami"]),
            }
            for row in rows
        ]

    def with_balances(self, queryset):
        """O'qituvchilar ro'yxatiga `balans_summa` (ledger yig'indisi) — bitta so'rovda."""
        return queryset.annotate(balans_summa=Sum("maosh_operatsiyalari__summa"))

    # -- yozish
    def add(self, **fields) -> MaoshOperatsiyasi:
        return MaoshOperatsiyasi.objects.create(**fields)

    def lock_oqituvchi(self, oqituvchi) -> None:
        """O'qituvchi qatorini qulflaydi: bir vaqtdagi maosh to'lovlari navbatga turadi (BIZ-02)."""
        Oqituvchi.objects.select_for_update().filter(pk=oqituvchi.pk).first()


class ChiqimRepository:
    def queryset_for(self, oqituvchi) -> QuerySet[Chiqim]:
        return (
            Chiqim.objects.filter(oqituvchi=oqituvchi)
            .select_related("tolagan")
            .order_by("-sana", "-pk")
        )

    def filter_by_davr(self, queryset: QuerySet[Chiqim], davr: date) -> QuerySet[Chiqim]:
        return queryset.filter(davr=davr)

    def add(self, **fields) -> Chiqim:
        return Chiqim.objects.create(**fields)


class AuditRepository:
    def record(
        self, *, user, amal: str, obyekt_turi: str, obyekt_id: int, tafsilot: dict, vaqt: datetime
    ) -> AuditJurnali:
        return AuditJurnali.objects.create(
            foydalanuvchi=user,
            amal=amal,
            obyekt_turi=obyekt_turi,
            obyekt_id=obyekt_id,
            tafsilot=tafsilot,
            vaqt=vaqt,
        )


class QarzRepository:
    """Qarzdorlik hisoboti uchun faol yozilishlar va ularning shu oydagi to'lovlari."""

    def yozilishlar(self, period: Period, guruh_id: int | None = None, query: str = ""):
        """Faol yozilishlar (shu oygacha boshlangan) + `tolangan_summa` (amaldagi to'lovlar).

        Hisobot JORIY holatga qarab: to'xtatilgan/tugagan yozilishlar kiritilmaydi.
        """
        oxirgi_kun = period.shift(1).first_day() - timedelta(days=1)
        queryset = (
            Yozilish.objects.filter(holat=Yozilish.Holat.FAOL, boshlangan__lte=oxirgi_kun)
            .select_related("oquvchi", "guruh")
            .annotate(
                tolangan_summa=Sum(
                    "tolovlar__summa",
                    filter=Q(
                        tolovlar__davr=period.first_day(),
                        tolovlar__bekor_qilingan__isnull=True,
                    ),
                )
            )
            .order_by("guruh__nomi", "oquvchi__familiya", "oquvchi__ism", "pk")
        )
        if guruh_id is not None:
            queryset = queryset.filter(guruh_id=guruh_id)
        return search_queryset(
            queryset,
            query,
            fields=("oquvchi__ism", "oquvchi__familiya"),
            phone_fields=("oquvchi__telefon",),
        )
