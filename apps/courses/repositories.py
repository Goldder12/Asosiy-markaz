"""Kurslar uchun ORM so'rovlari (faqat shu yerda). Servislar `interfaces.py` ga tayanadi."""
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, QuerySet

from apps.core.search import search_queryset
from apps.students.models import Oquvchi
from apps.teachers.repositories import OqituvchiRepository

from .exceptions import DuplicateEnrollment
from .models import Fan, Guruh, Yozilish

FAOL = "faol"
ARXIV = "arxiv"
HAMMASI = "hammasi"

# Guruh a'zosi hisoblanadigan holatlar (to'xtatilgan ham a'zo — faqat vaqtincha darsga kelmaydi).
OPEN_HOLATLAR = (Yozilish.Holat.FAOL, Yozilish.Holat.TOXTATILGAN)


class FanRepository:
    def queryset(self) -> QuerySet[Fan]:
        """Guruhlar soni bitta so'rovda (N+1 yo'q); doim aniq tartibda (PERF-03)."""
        return Fan.objects.annotate(guruhlar_soni=Count("guruhlar")).order_by("nomi", "pk")

    def search(self, queryset: QuerySet[Fan], query: str) -> QuerySet[Fan]:
        return search_queryset(queryset, query, fields=("nomi",))

    def name_taken(self, nomi: str, exclude_pk: int | None = None) -> bool:
        queryset = Fan.objects.filter(nomi__iexact=nomi)
        if exclude_pk is not None:
            queryset = queryset.exclude(pk=exclude_pk)
        return queryset.exists()

    def has_groups(self, fan: Fan) -> bool:
        return fan.guruhlar.exists()

    def create(self, **fields) -> Fan:
        return Fan.objects.create(**fields)

    def save(self, fan: Fan, update_fields=None) -> None:
        fan.save(update_fields=update_fields)

    def delete(self, fan: Fan) -> None:
        fan.delete()


class GuruhRepository:
    def queryset(self) -> QuerySet[Guruh]:
        """Fan va o'qituvchi JOIN bilan, faol o'quvchilar soni bitta so'rovda (PERF-01)."""
        return (
            Guruh.objects.select_related("fan", "oqituvchi")
            .annotate(
                oquvchilar_soni=Count(
                    "yozilishlar", filter=Q(yozilishlar__holat=Yozilish.Holat.FAOL)
                )
            )
            .order_by("nomi", "pk")
        )

    def filter_by_holat(self, queryset: QuerySet[Guruh], holat: str) -> QuerySet[Guruh]:
        if holat == FAOL:
            return queryset.filter(faol=True)
        if holat == ARXIV:
            return queryset.filter(faol=False)
        return queryset

    def search(self, queryset: QuerySet[Guruh], query: str) -> QuerySet[Guruh]:
        return search_queryset(queryset, query, fields=("nomi", "fan__nomi", "oqituvchi__ism"))

    def assignable_oqituvchilar(self, current_pk: int | None = None):
        """Guruhga tayinlash mumkin o'qituvchilar: faollar (+ hozirgisi, arxivda bo'lsa ham)."""
        condition = Q(faol=True)
        if current_pk is not None:
            condition |= Q(pk=current_pk)
        return OqituvchiRepository().queryset().filter(condition)

    def name_taken(self, nomi: str, exclude_pk: int | None = None) -> bool:
        queryset = Guruh.objects.filter(nomi__iexact=nomi)
        if exclude_pk is not None:
            queryset = queryset.exclude(pk=exclude_pk)
        return queryset.exists()

    def open_enrollment_count(self, guruh: Guruh) -> int:
        return guruh.yozilishlar.filter(holat__in=OPEN_HOLATLAR).count()

    def create(self, **fields) -> Guruh:
        return Guruh.objects.create(**fields)

    def save(self, guruh: Guruh, update_fields=None) -> None:
        guruh.save(update_fields=update_fields)


class YozilishRepository:
    def queryset(self) -> QuerySet[Yozilish]:
        """O'quvchi va guruh JOIN bilan; doim aniq tartibda: familiya, ism, pk."""
        return Yozilish.objects.select_related("oquvchi", "guruh").order_by(
            "oquvchi__familiya", "oquvchi__ism", "pk"
        )

    def for_guruh(self, queryset: QuerySet[Yozilish], guruh: Guruh) -> QuerySet[Yozilish]:
        return queryset.filter(guruh=guruh)

    def filter_by_holat(self, queryset: QuerySet[Yozilish], holat: str) -> QuerySet[Yozilish]:
        if holat == HAMMASI:
            return queryset
        return queryset.filter(holat=holat)

    def search(self, queryset: QuerySet[Yozilish], query: str) -> QuerySet[Yozilish]:
        return search_queryset(
            queryset,
            query,
            fields=("oquvchi__ism", "oquvchi__familiya"),
            phone_fields=("oquvchi__telefon",),
        )

    def find_open(self, oquvchi: Oquvchi, guruh: Guruh) -> Yozilish | None:
        return Yozilish.objects.filter(
            oquvchi=oquvchi, guruh=guruh, holat__in=OPEN_HOLATLAR
        ).first()

    def open_oquvchi_ids(self, guruh: Guruh) -> set[int]:
        """Guruh a'zolari id'lari — shablonda `in` tekshiruvi uchun bitta so'rov (PERF-01)."""
        return set(
            Yozilish.objects.filter(guruh=guruh, holat__in=OPEN_HOLATLAR).values_list(
                "oquvchi_id", flat=True
            )
        )

    def find_oquvchilar(self, ids) -> list[Oquvchi]:
        return list(
            Oquvchi.objects.filter(pk__in=list(ids)).order_by("familiya", "ism", "pk")
        )

    def add(self, **fields) -> Yozilish:
        """Poyga holatida (ikki kassir bir vaqtda) UNIQUE cheklov DomainError'ga aylanadi."""
        try:
            with transaction.atomic():
                return Yozilish.objects.create(**fields)
        except IntegrityError as exc:
            raise DuplicateEnrollment() from exc

    def save(self, yozilish: Yozilish, update_fields=None) -> None:
        yozilish.save(update_fields=update_fields)
