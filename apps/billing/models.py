"""Pul oqimi modellari.

Asosiy qoida: modelning `save()` da BOSHQA model holatiga yon ta'sir YO'Q. O'qituvchi balansi —
`SUM(MaoshOperatsiyasi.summa)`; to'lov/maosh o'zgarishi faqat `services/` da, tranzaksiyada.
"""

from uuid import uuid4

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import AppendOnlyModel, TimeStampedModel
from apps.core.money import MoneyField


class Tolov(TimeStampedModel):
    """O'quvchining guruh uchun bir oylik to'lovi.

    O'chirilmaydi va tahrirlanmaydi: xato bo'lsa `bekor_qilingan` belgilanadi (storno) va yangi
    to'lov qabul qilinadi. Fan/guruh/o'qituvchi/o'quvchi — `yozilish` orqali (ortiqcha FK yo'q).
    """

    uuid = models.UUIDField("Havola", default=uuid4, unique=True, editable=False)
    yozilish = models.ForeignKey(
        "courses.Yozilish",
        verbose_name="Yozilish",
        on_delete=models.PROTECT,
        related_name="tolovlar",
    )
    davr = models.DateField("Davr (oy)", help_text="Oyning 1-kuni.")
    summa = MoneyField("Summa")
    tolangan_vaqt = models.DateTimeField("To'langan vaqt", default=timezone.now)
    qabul_qilgan = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Qabul qilgan",
        on_delete=models.PROTECT,
        related_name="qabul_qilingan_tolovlar",
    )
    izoh = models.CharField("Izoh", max_length=255, blank=True)
    bekor_qilingan = models.DateTimeField("Bekor qilingan vaqt", null=True, blank=True)
    bekor_qilgan = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Bekor qilgan",
        on_delete=models.PROTECT,
        related_name="bekor_qilingan_tolovlar",
        null=True,
        blank=True,
    )
    bekor_sababi = models.CharField("Bekor qilish sababi", max_length=255, blank=True)

    class Meta:
        verbose_name = "To'lov"
        verbose_name_plural = "To'lovlar"
        ordering = ["-tolangan_vaqt", "-pk"]
        indexes = [
            models.Index(fields=["davr"], name="tolov_davr_idx"),
            models.Index(fields=["tolangan_vaqt"], name="tolov_tolangan_vaqt_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(summa__gt=0), name="tolov_summa_gt_0"),
            # Bir yozilish uchun bir oyga bitta AMALDAGI (bekor qilinmagan) to'lov — bazada.
            models.UniqueConstraint(
                fields=["yozilish", "davr"],
                condition=Q(bekor_qilingan__isnull=True),
                name="tolov_yozilish_davr_faol_unique",
            ),
        ]

    def __str__(self):
        return f"{self.yozilish} — {self.davr:%Y-%m} — {self.summa}"

    @property
    def is_cancelled(self) -> bool:
        return self.bekor_qilingan is not None


class Chiqim(TimeStampedModel):
    """O'qituvchiga to'langan maosh (kassadan chiqim). Balansdan ayirish — ledger orqali."""

    oqituvchi = models.ForeignKey(
        "teachers.Oqituvchi",
        verbose_name="O'qituvchi",
        on_delete=models.PROTECT,
        related_name="chiqimlar",
    )
    summa = MoneyField("Summa")
    davr = models.DateField("Qaysi oy uchun", help_text="Oyning 1-kuni.")
    sana = models.DateTimeField("Sana", default=timezone.now)
    tolagan = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="To'lagan",
        on_delete=models.PROTECT,
        related_name="maosh_chiqimlari",
    )
    izoh = models.CharField("Izoh", max_length=255, blank=True)

    class Meta:
        verbose_name = "Chiqim"
        verbose_name_plural = "Chiqimlar"
        ordering = ["-sana", "-pk"]
        indexes = [
            models.Index(fields=["davr"], name="chiqim_davr_idx"),
            models.Index(fields=["sana"], name="chiqim_sana_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(summa__gt=0), name="chiqim_summa_gt_0"),
        ]

    def __str__(self):
        return f"{self.oqituvchi} — {self.summa}"


class MaoshOperatsiyasi(AppendOnlyModel):
    """O'qituvchi hisobi jurnali (ledger): faqat qo'shiladi, o'zgarmaydi, o'chirilmaydi.

    `summa` ishorali: hisoblangan > 0, to'langan < 0. `oqituvchi.balans = SUM(summa)`.
    """

    class Turi(models.TextChoices):
        HISOBLANGAN = "hisoblangan", "Hisoblangan"
        TOLANGAN = "tolangan", "To'langan"
        TUZATISH = "tuzatish", "Tuzatish"
        STORNO = "storno", "Storno"

    oqituvchi = models.ForeignKey(
        "teachers.Oqituvchi",
        verbose_name="O'qituvchi",
        on_delete=models.PROTECT,
        related_name="maosh_operatsiyalari",
    )
    turi = models.CharField("Turi", max_length=12, choices=Turi.choices)
    summa = MoneyField("Summa (±)")
    tolov = models.ForeignKey(
        Tolov,
        verbose_name="To'lov",
        on_delete=models.PROTECT,
        related_name="maosh_operatsiyalari",
        null=True,
        blank=True,
    )
    chiqim = models.OneToOneField(
        Chiqim,
        verbose_name="Chiqim",
        on_delete=models.PROTECT,
        related_name="maosh_operatsiyasi",
        null=True,
        blank=True,
    )
    davr = models.DateField("Davr (oy)")
    izoh = models.CharField("Izoh", max_length=255, blank=True)
    created_at = models.DateTimeField("Yaratilgan", auto_now_add=True)

    class Meta:
        verbose_name = "Maosh operatsiyasi"
        verbose_name_plural = "Maosh operatsiyalari"
        ordering = ["-created_at", "-pk"]
        indexes = [
            models.Index(fields=["oqituvchi", "davr"], name="maosh_oqituvchi_davr_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(summa__lt=0) | Q(summa__gt=0), name="maosh_summa_nol_emas"
            ),
            # Ishora turga mos: hisoblangan > 0, to'langan < 0 (storno/tuzatish — ikkala ishora).
            models.CheckConstraint(
                condition=Q(turi="hisoblangan", summa__gt=0)
                | Q(turi="tolangan", summa__lt=0)
                | Q(turi__in=["storno", "tuzatish"]),
                name="maosh_ishora_turga_mos",
            ),
        ]

    def __str__(self):
        return f"{self.oqituvchi} — {self.get_turi_display()} — {self.summa}"


class AuditJurnali(AppendOnlyModel):
    """Audit (SEC-07): kim, qachon, nimani o'zgartirdi. O'zgarmaydi."""

    class Amal(models.TextChoices):
        TOLOV_QABUL = "tolov_qabul", "To'lov qabul qilindi"
        TOLOV_BEKOR = "tolov_bekor", "To'lov bekor qilindi"
        MAOSH_TOLASH = "maosh_tolash", "Maosh to'landi"

    vaqt = models.DateTimeField("Vaqt", default=timezone.now)
    foydalanuvchi = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Foydalanuvchi",
        on_delete=models.PROTECT,
        related_name="audit_yozuvlari",
    )
    amal = models.CharField("Amal", max_length=20, choices=Amal.choices)
    obyekt_turi = models.CharField("Obyekt turi", max_length=30)
    obyekt_id = models.BigIntegerField("Obyekt ID")
    tafsilot = models.JSONField("Tafsilot", default=dict, blank=True)

    class Meta:
        verbose_name = "Audit yozuvi"
        verbose_name_plural = "Audit jurnali"
        ordering = ["-vaqt", "-pk"]
        indexes = [
            models.Index(fields=["obyekt_turi", "obyekt_id"], name="audit_obyekt_idx"),
            models.Index(fields=["vaqt"], name="audit_vaqt_idx"),
        ]

    def __str__(self):
        return f"{self.vaqt:%Y-%m-%d %H:%M} {self.foydalanuvchi} {self.amal}"
