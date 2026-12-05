from django.db import migrations, models

import apps.core.validators


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Oquvchi",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Yaratilgan")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Yangilangan")),
                ("ism", models.CharField(max_length=100, verbose_name="Ism")),
                ("familiya", models.CharField(max_length=100, verbose_name="Familiya")),
                ("manzil", models.TextField(blank=True, verbose_name="Manzil")),
                ("maktab", models.CharField(max_length=200, verbose_name="Maktab")),
                (
                    "telefon",
                    models.CharField(
                        max_length=20,
                        validators=[apps.core.validators.validate_phone],
                        verbose_name="Telefon raqam",
                    ),
                ),
                (
                    "ota_onasi",
                    models.CharField(
                        blank=True, max_length=200, null=True, verbose_name="Ota-onasi"
                    ),
                ),
                (
                    "ota_ona_telefon",
                    models.CharField(
                        blank=True,
                        max_length=20,
                        null=True,
                        validators=[apps.core.validators.validate_phone],
                        verbose_name="Ota-onaning telefoni",
                    ),
                ),
                (
                    "holat",
                    models.CharField(
                        choices=[("faol", "Faol"), ("arxiv", "Arxivda")],
                        default="faol",
                        max_length=10,
                        verbose_name="Holat",
                    ),
                ),
            ],
            options={
                "verbose_name": "O'quvchi",
                "verbose_name_plural": "O'quvchilar",
                "ordering": ["familiya", "ism"],
            },
        ),
        migrations.AddIndex(
            model_name="oquvchi",
            index=models.Index(fields=["familiya", "ism"], name="oquvchi_fio_idx"),
        ),
        migrations.AddIndex(
            model_name="oquvchi",
            index=models.Index(fields=["telefon"], name="oquvchi_telefon_idx"),
        ),
    ]
