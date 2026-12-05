from django.db import migrations, models

import apps.core.validators


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Oqituvchi",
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
                (
                    "telefon",
                    models.CharField(
                        max_length=20,
                        validators=[apps.core.validators.validate_phone],
                        verbose_name="Telefon raqam",
                    ),
                ),
                (
                    "foiz",
                    models.DecimalField(
                        decimal_places=2,
                        default=0,
                        max_digits=5,
                        validators=[apps.core.validators.validate_percent],
                        verbose_name="Foiz",
                    ),
                ),
                ("faol", models.BooleanField(default=True, verbose_name="Faol")),
            ],
            options={
                "verbose_name": "O'qituvchi",
                "verbose_name_plural": "O'qituvchilar",
                "ordering": ["ism"],
            },
        ),
        migrations.AddConstraint(
            model_name="oqituvchi",
            constraint=models.CheckConstraint(
                condition=models.Q(("foiz__gte", 0), ("foiz__lte", 100)),
                name="oqituvchi_foiz_0_100",
            ),
        ),
    ]
