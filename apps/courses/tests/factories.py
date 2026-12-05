"""Testlar uchun yordamchilar (test_*.py emas — avtomatik yig'ilmaydi)."""
from decimal import Decimal

from apps.courses.models import Fan, Guruh, Yozilish
from apps.students.models import Oquvchi
from apps.teachers.models import Oqituvchi


def make_fan(nomi="Matematika"):
    return Fan.objects.create(nomi=nomi)


def make_oqituvchi(ism="Dilshod", faol=True):
    return Oqituvchi.objects.create(
        ism=ism, telefon="+998901234567", foiz=Decimal("40"), faol=faol
    )


def make_oquvchi(ism="Ali", familiya="Valiyev", holat=Oquvchi.Holat.FAOL):
    return Oquvchi.objects.create(
        ism=ism, familiya=familiya, maktab="5-maktab", telefon="+998901112233", holat=holat
    )


def make_guruh(nomi="Mat-1", fan=None, oqituvchi=None, narx=Decimal("300000"), **extra):
    return Guruh.objects.create(
        nomi=nomi,
        fan=fan or make_fan(f"Fan-{nomi}"),
        oqituvchi=oqituvchi or make_oqituvchi(f"Ustoz-{nomi}"),
        daraja=Guruh.Daraja.KATTA,
        narx=narx,
        **extra,
    )


def make_yozilish(guruh, oquvchi=None, **extra):
    return Yozilish.objects.create(guruh=guruh, oquvchi=oquvchi or make_oquvchi(), **extra)
