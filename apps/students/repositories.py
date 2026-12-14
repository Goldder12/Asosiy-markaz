"""O'quvchilar uchun ORM so'rovlari (faqat shu yerda)."""

from django.db.models import QuerySet

from apps.core.search import search_queryset

from .models import Oquvchi

HAMMASI = "hammasi"


class OquvchiRepository:
    def queryset(self) -> QuerySet[Oquvchi]:
        """Doim aniq tartibda (PERF-03): familiya, ism, pk."""
        return Oquvchi.objects.order_by("familiya", "ism", "pk")

    def filter_by_holat(self, queryset: QuerySet[Oquvchi], holat: str) -> QuerySet[Oquvchi]:
        if holat == HAMMASI:
            return queryset
        return queryset.filter(holat=holat)

    def search(self, queryset: QuerySet[Oquvchi], query: str) -> QuerySet[Oquvchi]:
        return search_queryset(
            queryset, query, fields=("ism", "familiya"), phone_fields=("telefon",)
        )

    def create(self, **fields) -> Oquvchi:
        return Oquvchi.objects.create(**fields)

    def save(self, oquvchi: Oquvchi, update_fields=None) -> None:
        oquvchi.save(update_fields=update_fields)
