from django.test import SimpleTestCase, TestCase

from apps.core.exceptions import DomainError
from apps.students.models import Oquvchi
from apps.students.services import OquvchiService

DATA = {
    "ism": " Ali ",
    "familiya": "Valiyev",
    "maktab": "5-maktab",
    "manzil": "",
    "telefon": "90 123-45-67",
    "ota_onasi": "",
    "ota_ona_telefon": "",
    "holat": "arxiv",  # ruxsat etilmagan maydon — e'tiborga olinmaydi
}


class FakeRepository:
    def __init__(self):
        self.created = []
        self.saved = []

    def create(self, **fields):
        self.created.append(fields)
        return Oquvchi(**fields)

    def save(self, oquvchi, update_fields=None):
        self.saved.append((oquvchi, update_fields))


class OquvchiServiceFakeTests(SimpleTestCase):
    """Service soxta repository bilan ishlaydi (bazasiz)."""

    def test_create_telefonni_normallashtiradi_va_ortiqcha_maydonni_tashlaydi(self):
        repo = FakeRepository()
        OquvchiService(repo).create(DATA)
        fields = repo.created[0]
        self.assertEqual(fields["ism"], "Ali")
        self.assertEqual(fields["telefon"], "+998901234567")
        self.assertIsNone(fields["ota_onasi"])
        self.assertIsNone(fields["ota_ona_telefon"])
        self.assertNotIn("holat", fields)

    def test_yaroqsiz_telefon_domain_error(self):
        with self.assertRaises(DomainError):
            OquvchiService(FakeRepository()).create({**DATA, "telefon": "xato"})

    def test_bosh_telefon_domain_error(self):
        with self.assertRaises(DomainError):
            OquvchiService(FakeRepository()).create({**DATA, "telefon": ""})


class OquvchiServiceTests(TestCase):
    def setUp(self):
        self.service = OquvchiService()
        self.oquvchi = self.service.create(DATA)

    def test_create(self):
        self.assertEqual(self.oquvchi.telefon, "+998901234567")
        self.assertEqual(self.oquvchi.holat, Oquvchi.Holat.FAOL)

    def test_update(self):
        self.service.update(self.oquvchi, {"maktab": "7-maktab", "telefon": "+998 93 000 00 00"})
        self.oquvchi.refresh_from_db()
        self.assertEqual(self.oquvchi.maktab, "7-maktab")
        self.assertEqual(self.oquvchi.telefon, "+998930000000")

    def test_arxivlash_va_tiklash(self):
        self.service.archive(self.oquvchi)
        self.oquvchi.refresh_from_db()
        self.assertEqual(self.oquvchi.holat, Oquvchi.Holat.ARXIV)
        self.service.restore(self.oquvchi)
        self.oquvchi.refresh_from_db()
        self.assertEqual(self.oquvchi.holat, Oquvchi.Holat.FAOL)

    def test_arxivlash_ma_lumotni_ochirmaydi(self):
        self.service.archive(self.oquvchi)
        self.assertEqual(Oquvchi.objects.count(), 1)

    def test_ikki_marta_arxivlash_xato(self):
        self.service.archive(self.oquvchi)
        with self.assertRaises(DomainError):
            self.service.archive(self.oquvchi)

    def test_faol_o_quvchini_tiklash_xato(self):
        with self.assertRaises(DomainError):
            self.service.restore(self.oquvchi)
