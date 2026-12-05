import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models

import apps.core.money
import apps.core.validators


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("students", "0001_initial"),
        ("teachers", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Fan",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Yaratilgan")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Yangilangan")),
                ("nomi", models.CharField(max_length=100, unique=True, verbose_name="Nomi")),
            ],
            options={
                "verbose_name": "Fan",
                "verbose_name_plural": "Fanlar",
                "ordering": ["nomi"],
            },
        ),
        migrations.CreateModel(
            name="Guruh",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Yaratilgan")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Yangilangan")),
                ("nomi", models.CharField(max_length=100, unique=True, verbose_name="Nomi")),
                (
                    "daraja",
                    models.CharField(
                        choices=[("katta", "Katta"), ("orta", "O'rta"), ("kichik", "Kichik")],
                        max_length=10,
                        verbose_name="Daraja",
                    ),
                ),
                (
                    "narx",
                    apps.core.money.MoneyField(
                        validators=[django.core.validators.MinValueValidator(0)],
                        verbose_name="Oylik narx",
                    ),
                ),
                ("kutish", models.BooleanField(default=False, verbose_name="Kutish ro'yxatida")),
                ("faol", models.BooleanField(default=True, verbose_name="Faol")),
                (
                    "fan",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="guruhlar",
                        to="courses.fan",
                        verbose_name="Fan",
                    ),
                ),
                (
                    "oqituvchi",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="guruhlar",
                        to="teachers.oqituvchi",
                        verbose_name="O'qituvchi",
                    ),
                ),
            ],
            options={
                "verbose_name": "Guruh",
                "verbose_name_plural": "Guruhlar",
                "ordering": ["nomi"],
            },
        ),
        migrations.CreateModel(
            name="Yozilish",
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
                    "boshlangan",
                    models.DateField(
                        default=django.utils.timezone.localdate, verbose_name="Boshlangan"
                    ),
                ),
                ("tugagan", models.DateField(blank=True, null=True, verbose_name="Tugagan")),
                (
                    "chegirma",
                    models.DecimalField(
                        decimal_places=2,
                        default=0,
                        max_digits=5,
                        validators=[apps.core.validators.validate_percent],
                        verbose_name="Chegirma (%)",
                    ),
                ),
                (
                    "holat",
                    models.CharField(
                        choices=[
                            ("faol", "Faol"),
                            ("toxtatilgan", "To'xtatilgan"),
                            ("tugagan", "Tugagan"),
                        ],
                        default="faol",
                        max_length=12,
                        verbose_name="Holat",
                    ),
                ),
                (
                    "guruh",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="yozilishlar",
                        to="courses.guruh",
                        verbose_name="Guruh",
                    ),
                ),
                (
                    "oquvchi",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="yozilishlar",
                        to="students.oquvchi",
                        verbose_name="O'quvchi",
                    ),
                ),
            ],
            options={
                "verbose_name": "Yozilish",
                "verbose_name_plural": "Yozilishlar",
                "ordering": ["-boshlangan", "-pk"],
            },
        ),
        migrations.AddConstraint(
            model_name="guruh",
            constraint=models.CheckConstraint(
                condition=models.Q(("narx__gte", 0)), name="guruh_narx_gte_0"
            ),
        ),
        migrations.AddIndex(
            model_name="yozilish",
            index=models.Index(fields=["guruh", "holat"], name="yozilish_guruh_holat_idx"),
        ),
        migrations.AddConstraint(
            model_name="yozilish",
            constraint=models.UniqueConstraint(
                condition=models.Q(("holat", "faol")),
                fields=("oquvchi", "guruh"),
                name="yozilish_faol_unique",
            ),
        ),
        migrations.AddConstraint(
            model_name="yozilish",
            constraint=models.CheckConstraint(
                condition=models.Q(("chegirma__gte", 0), ("chegirma__lte", 100)),
                name="yozilish_chegirma_0_100",
            ),
        ),
        migrations.AddConstraint(
            model_name="yozilish",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("tugagan__isnull", True),
                    ("tugagan__gte", models.F("boshlangan")),
                    _connector="OR",
                ),
                name="yozilish_tugagan_keyin",
            ),
        ),
    ]
