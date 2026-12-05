from decimal import Decimal

from django.test import SimpleTestCase, TestCase

from apps.core.exceptions import DomainError
from apps.teachers.models import Oqituvchi
from apps.teachers.services import OqituvchiService

DATA = {"ism": " Dilshod ", "telefon": "90 123 45 67", "foiz": Decimal("40"), "maosh": 5000}


class FakeRepository:
    def __init__(self):
        self.created = []

    def create(self, **fields):
        self.created.append(fields)
        return Oqituvchi(**fields)

    def save(self, oqituvchi, update_fields=None):
        pass


class OqituvchiServiceFakeTests(SimpleTestCase):
    def test_create_maoshni_tashlaydi_va_normallashtiradi(self):
        repo = FakeRepository()
        OqituvchiService(repo).create(DATA)
        fields = repo.created[0]
        expected = {"ism": "Dilshod", "telefon": "+998901234567", "foiz": Decimal("40")}
        self.assertEqual(fields, expected)

    def test_foiz_chegaradan_tashqarida(self):
        for bad in (Decimal("101"), Decimal("-1"), "abc"):
            with self.subTest(foiz=bad), self.assertRaises(DomainError):
                OqituvchiService(FakeRepository()).create({**DATA, "foiz": bad})

    def test_bosh_foiz_nol(self):
        repo = FakeRepository()
        OqituvchiService(repo).create({**DATA, "foiz": None})
        self.assertEqual(repo.created[0]["foiz"], Decimal(0))

    def test_yaroqsiz_telefon(self):
        with self.assertRaises(DomainError):
            OqituvchiService(FakeRepository()).create({**DATA, "telefon": "xato"})


class OqituvchiServiceTests(TestCase):
    def setUp(self):
        self.service = OqituvchiService()
        self.oqituvchi = self.service.create(DATA)

    def test_update(self):
        self.service.update(self.oqituvchi, {"foiz": "55.5"})
        self.oqituvchi.refresh_from_db()
        self.assertEqual(self.oqituvchi.foiz, Decimal("55.50"))

    def test_arxivlash_va_tiklash(self):
        self.service.archive(self.oqituvchi)
        self.oqituvchi.refresh_from_db()
        self.assertFalse(self.oqituvchi.faol)
        self.assertEqual(Oqituvchi.objects.count(), 1)
        self.service.restore(self.oqituvchi)
        self.oqituvchi.refresh_from_db()
        self.assertTrue(self.oqituvchi.faol)

    def test_takroriy_arxivlash_va_tiklash_xato(self):
        with self.assertRaises(DomainError):
            self.service.restore(self.oqituvchi)
        self.service.archive(self.oqituvchi)
        with self.assertRaises(DomainError):
            self.service.archive(self.oqituvchi)
