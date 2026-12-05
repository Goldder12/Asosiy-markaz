"""Biznes qoidalari buzilganda ko'tariladigan istisnolar (view ularni formaga xato qilib qo'shadi)."""


class DomainError(Exception):
    default_message = "Amalni bajarib bo'lmadi."

    def __init__(self, message: str | None = None):
        super().__init__(message or self.default_message)


class InsufficientBalance(DomainError):
    default_message = "Balans yetarli emas."


class DuplicatePayment(DomainError):
    default_message = "Bu davr uchun to'lov allaqachon qabul qilingan."

    def __init__(self, davr=None):
        message = f"{davr} uchun to'lov allaqachon qabul qilingan." if davr else None
        super().__init__(message)


class ImmutableRecordError(Exception):
    """O'zgarmas jurnal yozuvini o'zgartirish/o'chirishga urinish — dasturlash xatosi (500)."""
