"""O'qituvchilar uchun ORM so'rovlari (faqat shu yerda)."""

from django.db.models import QuerySet

from apps.core.search import search_queryset

from .models import Oqituvchi

FAOL = "faol"
ARXIV = "arxiv"
HAMMASI = "hammasi"


class OqituvchiRepository:
    def queryset(self) -> QuerySet[Oqituvchi]:
        """Doim aniq tartibda (PERF-03): ism, pk."""
        return Oqituvchi.objects.order_by("ism", "pk")

    def filter_by_holat(self, queryset: QuerySet[Oqituvchi], holat: str) -> QuerySet[Oqituvchi]:
        if holat == FAOL:
            return queryset.filter(faol=True)
        if holat == ARXIV:
            return queryset.filter(faol=False)
        return queryset

    def search(self, queryset: QuerySet[Oqituvchi], query: str) -> QuerySet[Oqituvchi]:
        return search_queryset(queryset, query, fields=("ism",), phone_fields=("telefon",))

    def create(self, **fields) -> Oqituvchi:
        return Oqituvchi.objects.create(**fields)

    def save(self, oqituvchi: Oqituvchi, update_fields=None) -> None:
        oqituvchi.save(update_fields=update_fields)
