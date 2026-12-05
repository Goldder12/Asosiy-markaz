import uuid

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

import apps.core.money


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("courses", "0001_initial"),
        ("teachers", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Tolov",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Yaratilgan")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Yangilangan")),
                (
                    "uuid",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, unique=True, verbose_name="Havola"
                    ),
                ),
                ("davr", models.DateField(help_text="Oyning 1-kuni.", verbose_name="Davr (oy)")),
                ("summa", apps.core.money.MoneyField(verbose_name="Summa")),
                (
                    "tolangan_vaqt",
                    models.DateTimeField(
                        default=django.utils.timezone.now, verbose_name="To'langan vaqt"
                    ),
                ),
                ("izoh", models.CharField(blank=True, max_length=255, verbose_name="Izoh")),
                (
                    "bekor_qilingan",
                    models.DateTimeField(
                        blank=True, null=True, verbose_name="Bekor qilingan vaqt"
                    ),
                ),
                (
                    "bekor_sababi",
                    models.CharField(
                        blank=True, max_length=255, verbose_name="Bekor qilish sababi"
                    ),
                ),
                (
                    "bekor_qilgan",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="bekor_qilingan_tolovlar",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Bekor qilgan",
                    ),
                ),
                (
                    "qabul_qilgan",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="qabul_qilingan_tolovlar",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Qabul qilgan",
                    ),
                ),
                (
                    "yozilish",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="tolovlar",
                        to="courses.yozilish",
                        verbose_name="Yozilish",
                    ),
                ),
            ],
            options={
                "verbose_name": "To'lov",
                "verbose_name_plural": "To'lovlar",
                "ordering": ["-tolangan_vaqt", "-pk"],
            },
        ),
        migrations.CreateModel(
            name="Chiqim",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Yaratilgan")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Yangilangan")),
                ("summa", apps.core.money.MoneyField(verbose_name="Summa")),
                (
                    "davr",
                    models.DateField(help_text="Oyning 1-kuni.", verbose_name="Qaysi oy uchun"),
                ),
                (
                    "sana",
                    models.DateTimeField(default=django.utils.timezone.now, verbose_name="Sana"),
                ),
                ("izoh", models.CharField(blank=True, max_length=255, verbose_name="Izoh")),
                (
                    "oqituvchi",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="chiqimlar",
                        to="teachers.oqituvchi",
                        verbose_name="O'qituvchi",
                    ),
                ),
                (
                    "tolagan",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="maosh_chiqimlari",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="To'lagan",
                    ),
                ),
            ],
            options={
                "verbose_name": "Chiqim",
                "verbose_name_plural": "Chiqimlar",
                "ordering": ["-sana", "-pk"],
            },
        ),
        migrations.CreateModel(
            name="MaoshOperatsiyasi",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                (
                    "turi",
                    models.CharField(
                        choices=[
                            ("hisoblangan", "Hisoblangan"),
                            ("tolangan", "To'langan"),
                            ("tuzatish", "Tuzatish"),
                            ("storno", "Storno"),
                        ],
                        max_length=12,
                        verbose_name="Turi",
                    ),
                ),
                ("summa", apps.core.money.MoneyField(verbose_name="Summa (±)")),
                ("davr", models.DateField(verbose_name="Davr (oy)")),
                ("izoh", models.CharField(blank=True, max_length=255, verbose_name="Izoh")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Yaratilgan")),
                (
                    "chiqim",
                    models.OneToOneField(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="maosh_operatsiyasi",
                        to="billing.chiqim",
                        verbose_name="Chiqim",
                    ),
                ),
                (
                    "oqituvchi",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="maosh_operatsiyalari",
                        to="teachers.oqituvchi",
                        verbose_name="O'qituvchi",
                    ),
                ),
                (
                    "tolov",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="maosh_operatsiyalari",
                        to="billing.tolov",
                        verbose_name="To'lov",
                    ),
                ),
            ],
            options={
                "verbose_name": "Maosh operatsiyasi",
                "verbose_name_plural": "Maosh operatsiyalari",
                "ordering": ["-created_at", "-pk"],
            },
        ),
        migrations.CreateModel(
            name="AuditJurnali",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                (
                    "vaqt",
                    models.DateTimeField(default=django.utils.timezone.now, verbose_name="Vaqt"),
                ),
                (
                    "amal",
                    models.CharField(
                        choices=[
                            ("tolov_qabul", "To'lov qabul qilindi"),
                            ("tolov_bekor", "To'lov bekor qilindi"),
                            ("maosh_tolash", "Maosh to'landi"),
                        ],
                        max_length=20,
                        verbose_name="Amal",
                    ),
                ),
                ("obyekt_turi", models.CharField(max_length=30, verbose_name="Obyekt turi")),
                ("obyekt_id", models.BigIntegerField(verbose_name="Obyekt ID")),
                (
                    "tafsilot",
                    models.JSONField(blank=True, default=dict, verbose_name="Tafsilot"),
                ),
                (
                    "foydalanuvchi",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="audit_yozuvlari",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Foydalanuvchi",
                    ),
                ),
            ],
            options={
                "verbose_name": "Audit yozuvi",
                "verbose_name_plural": "Audit jurnali",
                "ordering": ["-vaqt", "-pk"],
            },
        ),
        migrations.AddIndex(
            model_name="tolov",
            index=models.Index(fields=["davr"], name="tolov_davr_idx"),
        ),
        migrations.AddIndex(
            model_name="tolov",
            index=models.Index(fields=["tolangan_vaqt"], name="tolov_tolangan_vaqt_idx"),
        ),
        migrations.AddConstraint(
            model_name="tolov",
            constraint=models.CheckConstraint(
                condition=models.Q(("summa__gt", 0)), name="tolov_summa_gt_0"
            ),
        ),
        migrations.AddConstraint(
            model_name="tolov",
            constraint=models.UniqueConstraint(
                condition=models.Q(("bekor_qilingan__isnull", True)),
                fields=("yozilish", "davr"),
                name="tolov_yozilish_davr_faol_unique",
            ),
        ),
        migrations.AddIndex(
            model_name="chiqim",
            index=models.Index(fields=["davr"], name="chiqim_davr_idx"),
        ),
        migrations.AddIndex(
            model_name="chiqim",
            index=models.Index(fields=["sana"], name="chiqim_sana_idx"),
        ),
        migrations.AddConstraint(
            model_name="chiqim",
            constraint=models.CheckConstraint(
                condition=models.Q(("summa__gt", 0)), name="chiqim_summa_gt_0"
            ),
        ),
        migrations.AddIndex(
            model_name="maoshoperatsiyasi",
            index=models.Index(fields=["oqituvchi", "davr"], name="maosh_oqituvchi_davr_idx"),
        ),
        migrations.AddConstraint(
            model_name="maoshoperatsiyasi",
            constraint=models.CheckConstraint(
                condition=models.Q(("summa__lt", 0), ("summa__gt", 0), _connector="OR"),
                name="maosh_summa_nol_emas",
            ),
        ),
        migrations.AddConstraint(
            model_name="maoshoperatsiyasi",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("summa__gt", 0), ("turi", "hisoblangan")),
                    models.Q(("summa__lt", 0), ("turi", "tolangan")),
                    ("turi__in", ["storno", "tuzatish"]),
                    _connector="OR",
                ),
                name="maosh_ishora_turga_mos",
            ),
        ),
        migrations.AddIndex(
            model_name="auditjurnali",
            index=models.Index(fields=["obyekt_turi", "obyekt_id"], name="audit_obyekt_idx"),
        ),
        migrations.AddIndex(
            model_name="auditjurnali",
            index=models.Index(fields=["vaqt"], name="audit_vaqt_idx"),
        ),
    ]
