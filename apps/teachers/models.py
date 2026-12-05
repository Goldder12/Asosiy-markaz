from decimal import Decimal

from django.db import models
from django.db.models import Sum

from apps.core.models import TimeStampedModel
from apps.core.validators import validate_percent, validate_phone


class Oqituvchi(TimeStampedModel):
    """O'qituvchi. `maosh` maydoni yo'q: balans ledger (billing) yig'indisidan hisoblanadi."""

    ism = models.CharField("Ism", max_length=100)
    telefon = models.CharField("Telefon raqam", max_length=20, validators=[validate_phone])
    foiz = models.DecimalField(
        "Foiz", max_digits=5, decimal_places=2, default=0, validators=[validate_percent]
    )
    faol = models.BooleanField("Faol", default=True)

    class Meta:
        verbose_name = "O'qituvchi"
        verbose_name_plural = "O'qituvchilar"
        ordering = ["ism"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(foiz__gte=0, foiz__lte=100),
                name="oqituvchi_foiz_0_100",
            ),
        ]

    def __str__(self):
        return self.ism

    @property
    def balans(self) -> Decimal:
        """Maosh balansi = ledger yig'indisi: `SUM(MaoshOperatsiyasi.summa)`.

        Alohida saqlanadigan maydon YO'Q. `maosh_operatsiyalari` — `billing` ilovasi qo'shadigan
        teskari bog'lanish (`teachers` billing'ni import qilmaydi).
        """
        ledger = getattr(self, "maosh_operatsiyalari", None)
        if ledger is None:
            return Decimal(0)
        return ledger.aggregate(jami=Sum("summa"))["jami"] or Decimal(0)
