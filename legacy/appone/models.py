from django.db import models, transaction
from apptwo.models import Guruh


class Oquvchi(models.Model):
    ism = models.CharField(max_length=100, verbose_name="Ism")
    familiya = models.CharField(max_length=100, verbose_name="Familiya")
    manzil = models.TextField(verbose_name="Manzil")
    maktab = models.CharField(max_length=200, verbose_name="Maktab")
    telefon = models.CharField(max_length=15, verbose_name="Telefon raqam")
    ota_onasi = models.CharField(max_length=200, verbose_name="Ota-onasi", null=True, blank=True)
    ota_ona_telefon = models.CharField(max_length=15, verbose_name="Ota-onaning telefoni", null=True, blank=True)
    oylik_tulov = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Oylik to'lov")

    def __str__(self):
        return f"{self.ism} {self.familiya}"

class Fan(models.Model):
    nomi = models.CharField(max_length=30)
    guruh = models.ManyToManyField(Guruh)

    def __str__(self):
        return self.nomi

class Oqituvchi(models.Model):
    ism = models.CharField(max_length=30)
    tel = models.CharField(max_length=20)
    maosh = models.PositiveIntegerField(default=0)
    foiz = models.FloatField(default=0)
    fani = models.ManyToManyField(Fan)

    def __str__(self):
        return self.ism

class Chiqimlar(models.Model):
    oqituvchi = models.ForeignKey(Oqituvchi,on_delete=models.RESTRICT)
    sana = models.DateField(auto_now_add=True)
    summa = models.PositiveIntegerField()
    oy = models.CharField(max_length=30, choices=(
        ('Yanvar', 'Yanvar'), ('Fevral', 'Fevral'), ('Mart', 'Mart'), ('Aprel', 'Aprel'), ('May', 'May'),
        ('Iyun', 'Iyun'), ('Iyul', 'Iyul'),
        ('Avgust', 'Avgust'), ('Sentyabr', 'Sentyabr'), ('Oktyabr', 'Oktyabr'), ('Noyabr', 'Noyabr'),
        ('Decabr', 'Decabr')))

    def save(self, *args, **kwargs):

        with transaction.atomic():
            self.oqituvchi.maosh -= int(self.summa)
            self.oqituvchi.save()

            super().save(*args, **kwargs)

    def __str__(self):
        return self.oy
