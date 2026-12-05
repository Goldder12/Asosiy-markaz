from django.db import models

from apps.core.models import TimeStampedModel
from apps.core.validators import validate_phone


class Oquvchi(TimeStampedModel):
    """O'quvchi. O'chirilmaydi, arxivlanadi (`holat`). `oylik_tulov` yo'q — narx guruhda."""

    class Holat(models.TextChoices):
        FAOL = "faol", "Faol"
        ARXIV = "arxiv", "Arxivda"

    ism = models.CharField("Ism", max_length=100)
    familiya = models.CharField("Familiya", max_length=100)
    manzil = models.TextField("Manzil", blank=True)
    maktab = models.CharField("Maktab", max_length=200)
    telefon = models.CharField("Telefon raqam", max_length=20, validators=[validate_phone])
    ota_onasi = models.CharField("Ota-onasi", max_length=200, null=True, blank=True)
    ota_ona_telefon = models.CharField(
        "Ota-onaning telefoni",
        max_length=20,
        null=True,
        blank=True,
        validators=[validate_phone],
    )
    holat = models.CharField("Holat", max_length=10, choices=Holat.choices, default=Holat.FAOL)

    class Meta:
        verbose_name = "O'quvchi"
        verbose_name_plural = "O'quvchilar"
        ordering = ["familiya", "ism"]
        indexes = [
            models.Index(fields=["familiya", "ism"], name="oquvchi_fio_idx"),
            models.Index(fields=["telefon"], name="oquvchi_telefon_idx"),
        ]

    def __str__(self):
        return self.full_name

    @property
    def full_name(self) -> str:
        return f"{self.familiya} {self.ism}"

    @property
    def is_archived(self) -> bool:
        return self.holat == self.Holat.ARXIV
