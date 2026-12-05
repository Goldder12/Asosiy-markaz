from django.db import models, transaction
from django.utils import timezone

class Guruh(models.Model):
    nomi = models.CharField(max_length=100, unique=True)
    daraja = models.CharField(max_length=15, choices=(('Katta','Katta'),("O'rta","O'rta"),('Kichik','Kichik')), verbose_name="Daraja")
    narx = models.PositiveIntegerField()
    oquvchi = models.ManyToManyField('appone.Oquvchi')
    kutish = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.nomi}"

class Tolov(models.Model):
    oquvchi = models.ForeignKey("appone.Oquvchi", on_delete=models.RESTRICT, related_name='tolovlar', verbose_name="O'quvchi")
    summa = models.DecimalField(max_digits=10, decimal_places=0, verbose_name="To'lov miqdori")
    oqituvchi = models.ForeignKey("appone.Oqituvchi", on_delete=models.PROTECT)
    guruh = models.ForeignKey("apptwo.Guruh", on_delete=models.PROTECT)
    fan = models.ForeignKey("appone.Fan", on_delete=models.PROTECT)
    oy = models.CharField(max_length=20, verbose_name="Oy")
    sana = models.DateTimeField(auto_now_add=True, verbose_name="To'lov sanasi")

    def __str__(self):
        return f"{self.oquvchi} - {self.oy} - {self.summa} so'm"

    def save(self, *args, **kwargs):
        with transaction.atomic():
            self.oqituvchi.maosh += int(self.summa * (self.oqituvchi.foiz / 100))
            self.oqituvchi.save()
            super().save(*args, **kwargs)


