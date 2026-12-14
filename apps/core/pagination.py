"""Ro'yxat sahifalari uchun bitta mixin: qidiruv (?q=), limit (?limit=), paginatsiya (ARC-07)."""

from django.core.paginator import Paginator
from django.db.models import Q


class PaginatedSearchMixin:
    """`ListView` dan OLDIN qo'yiladi: `class X(PaginatedSearchMixin, ListView)`.

    `search_fields` — qidiruv bajariladigan maydonlar (`icontains`).
    `partials/pagination.html` shu mixin bergan `page_range` bilan ishlaydi.
    """

    paginate_by = 25
    limit_choices = (10, 25, 50, 100)
    search_fields: tuple[str, ...] = ()
    query_param = "q"
    limit_param = "limit"

    def get_search_query(self) -> str:
        return self.request.GET.get(self.query_param, "").strip()

    def get_paginate_by(self, queryset):
        try:
            limit = int(self.request.GET.get(self.limit_param, ""))
        except (TypeError, ValueError):
            return self.paginate_by
        return limit if limit in self.limit_choices else self.paginate_by

    def get_queryset(self):
        queryset = super().get_queryset()
        query = self.get_search_query()
        if query and self.search_fields:
            condition = Q()
            for field in self.search_fields:
                condition |= Q(**{f"{field}__icontains": query})
            queryset = queryset.filter(condition)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["q"] = self.get_search_query()
        context["limit"] = self.get_paginate_by(None)
        context["limit_choices"] = self.limit_choices
        page_obj = context.get("page_obj")
        if page_obj is not None:
            # None — "…" (oraliq) belgisi uchun
            context["page_range"] = [
                None if number == Paginator.ELLIPSIS else number
                for number in page_obj.paginator.get_elided_page_range(
                    page_obj.number, on_each_side=2, on_ends=1
                )
            ]
        return context
