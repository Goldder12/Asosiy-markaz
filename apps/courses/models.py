from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel
from apps.core.money import MoneyField, round_money
from apps.core.validators import validate_percent


class Fan(TimeStampedModel):
    """Fan (kurs yo'nalishi). Nomi noyob."""

    nomi = models.CharField("Nomi", max_length=100, unique=True)

    class Meta:
        verbose_name = "Fan"
        verbose_name_plural = "Fanlar"
        ordering = ["nomi"]

    def __str__(self):
        return self.nomi


class Guruh(TimeStampedModel):
    """Guruh: aynan BITTA fan va BITTA o'qituvchi (BIZ-05, BIZ-08) — bazada majburiy bog'lanish.

    O'chirilmaydi, arxivlanadi (`faol`). O'quvchilar `Yozilish` orqali bog'lanadi.
    """

    class Daraja(models.TextChoices):
        KATTA = "katta", "Katta"
        ORTA = "orta", "O'rta"
        KICHIK = "kichik", "Kichik"

    nomi = models.CharField("Nomi", max_length=100, unique=True)
    fan = models.ForeignKey(
        Fan, verbose_name="Fan", on_delete=models.PROTECT, related_name="guruhlar"
    )
    oqituvchi = models.ForeignKey(
        "teachers.Oqituvchi",
        verbose_name="O'qituvchi",
        on_delete=models.PROTECT,
        related_name="guruhlar",
    )
    daraja = models.CharField("Daraja", max_length=10, choices=Daraja.choices)
    narx = MoneyField("Oylik narx", validators=[MinValueValidator(0)])
    kutish = models.BooleanField("Kutish ro'yxatida", default=False)
    faol = models.BooleanField("Faol", default=True)

    class Meta:
        verbose_name = "Guruh"
        verbose_name_plural = "Guruhlar"
        ordering = ["nomi"]
        constraints = [
            models.CheckConstraint(condition=models.Q(narx__gte=0), name="guruh_narx_gte_0"),
        ]

    def __str__(self):
        return self.nomi


class Yozilish(TimeStampedModel):
    """O'quvchining guruhga yozilishi (`through`): sana, holat va individual chegirma (BIZ-13).

    Yozuv o'chirilmaydi — guruhdan chiqarish `tugagan` holatiga o'tkazish bilan bajariladi,
    shunda tarix (va 4-qismdagi to'lovlar) saqlanadi.
    """

    class Holat(models.TextChoices):
        FAOL = "faol", "Faol"
        TOXTATILGAN = "toxtatilgan", "To'xtatilgan"
        TUGAGAN = "tugagan", "Tugagan"

    oquvchi = models.ForeignKey(
        "students.Oquvchi",
        verbose_name="O'quvchi",
        on_delete=models.PROTECT,
        related_name="yozilishlar",
    )
    guruh = models.ForeignKey(
        Guruh, verbose_name="Guruh", on_delete=models.PROTECT, related_name="yozilishlar"
    )
    boshlangan = models.DateField("Boshlangan", default=timezone.localdate)
    tugagan = models.DateField("Tugagan", null=True, blank=True)
    chegirma = models.DecimalField(
        "Chegirma (%)", max_digits=5, decimal_places=2, default=0, validators=[validate_percent]
    )
    holat = models.CharField("Holat", max_length=12, choices=Holat.choices, default=Holat.FAOL)

    class Meta:
        verbose_name = "Yozilish"
        verbose_name_plural = "Yozilishlar"
        ordering = ["-boshlangan", "-pk"]
        indexes = [
            models.Index(fields=["guruh", "holat"], name="yozilish_guruh_holat_idx"),
        ]
        constraints = [
            # Bir o'quvchi bir guruhda bir vaqtda bitta FAOL yozilishga ega (tarix cheklanmaydi).
            models.UniqueConstraint(
                fields=["oquvchi", "guruh"],
                condition=models.Q(holat="faol"),
                name="yozilish_faol_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(chegirma__gte=0, chegirma__lte=100),
                name="yozilish_chegirma_0_100",
            ),
            models.CheckConstraint(
                condition=models.Q(tugagan__isnull=True)
                | models.Q(tugagan__gte=models.F("boshlangan")),
                name="yozilish_tugagan_keyin",
            ),
        ]

    def __str__(self):
        return f"{self.oquvchi} → {self.guruh}"

    @property
    def chegirmali_narx(self) -> Decimal:
        """Guruh oylik narxi chegirma hisobga olingan holda (butun so'mgacha yaxlitlanadi)."""
        return round_money(self.guruh.narx * (Decimal(100) - Decimal(self.chegirma)) / 100)
