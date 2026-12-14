"""Ro'yxatlar uchun server tomonidagi qidiruv (FE-04): butun bazadan qidiradi."""

import re

from django.db.models import Q

MAX_TOKENS = 6


def search_queryset(queryset, query: str, fields=(), phone_fields=()):
    """So'rovni so'zlarga bo'lib, HAR BIR so'z kamida bitta maydonda uchrashi shart (AND).

    - `fields` — matn maydonlari (`icontains`): \"Ali Valiyev\" ism va familiyadan topiladi;
    - `phone_fields` — so'zdagi raqamlar bo'yicha (`+998 90 123` → `99890123`) qidiriladi.
    """
    for token in (query or "").split()[:MAX_TOKENS]:
        condition = Q()
        for field in fields:
            condition |= Q(**{f"{field}__icontains": token})
        digits = re.sub(r"\D", "", token)
        if digits:
            for field in phone_fields:
                condition |= Q(**{f"{field}__contains": digits})
        queryset = queryset.filter(condition)
    return queryset
