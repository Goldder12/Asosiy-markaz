from django.db import models

from .exceptions import ImmutableRecordError


class TimeStampedModel(models.Model):
    """Barcha jadvallar uchun yaratilgan/yangilangan vaqti."""

    created_at = models.DateTimeField("Yaratilgan", auto_now_add=True)
    updated_at = models.DateTimeField("Yangilangan", auto_now=True)

    class Meta:
        abstract = True


class AppendOnlyQuerySet(models.QuerySet):
    """Faqat qo'shiladigan jadval: ommaviy `update()`/`delete()` ham taqiqlanadi."""

    def update(self, **kwargs):
        raise ImmutableRecordError("Jurnal yozuvlarini o'zgartirib bo'lmaydi.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ImmutableRecordError("Jurnal yozuvlarini o'zgartirib bo'lmaydi.")

    def delete(self):
        raise ImmutableRecordError("Jurnal yozuvlarini o'chirib bo'lmaydi.")


class AppendOnlyModel(models.Model):
    """O'zgarmas jurnal yozuvi (ledger, audit): faqat YARATILADI.

    Xato bo'lsa — o'chirilmaydi va tahrirlanmaydi, teskari (storno) yozuv qo'shiladi.
    `save()` boshqa modelga tegmaydi: bu faqat himoya.
    """

    objects = AppendOnlyQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ImmutableRecordError("Jurnal yozuvini o'zgartirib bo'lmaydi.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError("Jurnal yozuvini o'chirib bo'lmaydi.")
