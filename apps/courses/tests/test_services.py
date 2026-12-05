from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase

from apps.core.exceptions import DomainError
from apps.courses.exceptions import DuplicateEnrollment
from apps.courses.models import Fan, Guruh, Yozilish
from apps.courses.services import FanService, GuruhService, YozilishService

from .factories import make_fan, make_guruh, make_oqituvchi, make_oquvchi

BUGUN = date(2026, 12, 2)
HOLAT = Yozilish.Holat


# --- DB'siz (soxta repository) testlar: servis ORM'ni bilmasligini ko'rsatadi -----------------
class FakeFanRepo:
    def __init__(self, taken=(), has_groups=False):
        self.taken, self._has_groups = {t.lower() for t in taken}, has_groups
        self.created, self.saved, self.deleted = [], [], []

    def name_taken(self, nomi, exclude_pk=None):
        return nomi.lower() in self.taken

    def has_groups(self, fan):
        return self._has_groups

    def create(self, **fields):
        self.created.append(fields)
        return SimpleNamespace(pk=1, **fields)

    def save(self, fan, update_fields=None):
        self.saved.append(update_fields)

    def delete(self, fan):
        self.deleted.append(fan)


class FanServiceFakeTests(SimpleTestCase):
    def test_create_nomni_qirqadi(self):
        repo = FakeFanRepo()
        FanService(repo).create({"nomi": "  Fizika  "})
        self.assertEqual(repo.created, [{"nomi": "Fizika"}])

    def test_bosh_va_juda_uzun_nom(self):
        for bad in ("", "   ", None, "x" * 101):
            with self.subTest(nomi=bad), self.assertRaises(DomainError):
                FanService(FakeFanRepo()).create({"nomi": bad})

    def test_takroriy_nom_katta_kichik_harfsiz(self):
        with self.assertRaises(DomainError):
            FanService(FakeFanRepo(taken=["Fizika"])).create({"nomi": "FIZIKA"})

    def test_guruhi_bor_fan_ochirilmaydi(self):
        repo = FakeFanRepo(has_groups=True)
        with self.assertRaises(DomainError):
            FanService(repo).delete(SimpleNamespace(pk=1, nomi="Fizika"))
        self.assertEqual(repo.deleted, [])

    def test_guruhsiz_fan_ochiriladi(self):
        repo = FakeFanRepo()
        fan = SimpleNamespace(pk=1, nomi="Fizika")
        FanService(repo).delete(fan)
        self.assertEqual(repo.deleted, [fan])


class FakeGuruhRepo:
    def __init__(self, taken=(), open_count=0):
        self.taken, self.open_count = {t.lower() for t in taken}, open_count
        self.created, self.saved = [], []

    def name_taken(self, nomi, exclude_pk=None):
        return nomi.lower() in self.taken

    def open_enrollment_count(self, guruh):
        return self.open_count

    def create(self, **fields):
        self.created.append(fields)
        return SimpleNamespace(pk=1, **fields)

    def save(self, guruh, update_fields=None):
        self.saved.append(update_fields)


def guruh_data(**extra):
    data = {
        "nomi": " Ingliz-1 ",
        "fan": SimpleNamespace(pk=1),
        "oqituvchi": SimpleNamespace(pk=2, ism="Dilshod", faol=True),
        "daraja": "orta",
        "narx": "250000.4",
        "kutish": False,
    }
    data.update(extra)
    return data


class GuruhServiceFakeTests(SimpleTestCase):
    def test_create_tozalaydi(self):
        repo = FakeGuruhRepo()
        GuruhService(repo).create(guruh_data())
        fields = repo.created[0]
        self.assertEqual(fields["nomi"], "Ingliz-1")
        self.assertEqual(fields["narx"], Decimal("250000"))

    def test_fan_va_oqituvchi_majburiy(self):
        for name in ("fan", "oqituvchi"):
            with self.subTest(maydon=name), self.assertRaises(DomainError):
                GuruhService(FakeGuruhRepo()).create(guruh_data(**{name: None}))
            data = guruh_data()
            del data[name]
            with self.subTest(maydon=name, yoq=True), self.assertRaises(DomainError):
                GuruhService(FakeGuruhRepo()).create(data)

    def test_yaroqsiz_narx_va_daraja(self):
        for extra in ({"narx": "-1"}, {"narx": "abc"}, {"narx": "NaN"}, {"daraja": "yo'q"}):
            with self.subTest(**extra), self.assertRaises(DomainError):
                GuruhService(FakeGuruhRepo()).create(guruh_data(**extra))

    def test_arxivdagi_oqituvchi_tayinlanmaydi(self):
        arxiv = SimpleNamespace(pk=3, ism="Ketgan", faol=False)
        with self.assertRaises(DomainError):
            GuruhService(FakeGuruhRepo()).create(guruh_data(oqituvchi=arxiv))

    def test_takroriy_nom(self):
        with self.assertRaises(DomainError):
            GuruhService(FakeGuruhRepo(taken=["ingliz-1"])).create(guruh_data())

    def test_oquvchisi_bor_guruh_arxivlanmaydi(self):
        guruh = SimpleNamespace(pk=1, faol=True)
        repo = FakeGuruhRepo(open_count=2)
        with self.assertRaises(DomainError):
            GuruhService(repo).archive(guruh)
        self.assertTrue(guruh.faol)

    def test_arxivlash_va_tiklash(self):
        guruh = SimpleNamespace(pk=1, faol=True, oqituvchi=SimpleNamespace(ism="D", faol=True))
        service = GuruhService(FakeGuruhRepo())
        service.archive(guruh)
        self.assertFalse(guruh.faol)
        with self.assertRaises(DomainError):
            service.archive(guruh)
        service.restore(guruh)
        self.assertTrue(guruh.faol)
        with self.assertRaises(DomainError):
            service.restore(guruh)

    def test_arxivdagi_oqituvchi_bilan_tiklanmaydi(self):
        guruh = SimpleNamespace(pk=1, faol=False, oqituvchi=SimpleNamespace(ism="D", faol=False))
        with self.assertRaises(DomainError):
            GuruhService(FakeGuruhRepo()).restore(guruh)
        self.assertFalse(guruh.faol)


class FakeYozilishRepo:
    def __init__(self, existing=None, oquvchilar=()):
        self.existing, self.oquvchilar = existing, list(oquvchilar)
        self.added, self.saved = [], []

    def find_open(self, oquvchi, guruh):
        return self.existing

    def find_oquvchilar(self, ids):
        return [o for o in self.oquvchilar if o.pk in set(ids)]

    def add(self, **fields):
        self.added.append(fields)
        return SimpleNamespace(**fields)

    def save(self, yozilish, update_fields=None):
        self.saved.append(update_fields)


def oquvchi(pk=1, archived=False):
    return SimpleNamespace(pk=pk, is_archived=archived, full_name=f"Fam{pk} Ism")


def fake_service(repo=None):
    return YozilishService(repo or FakeYozilishRepo(), today=lambda: BUGUN)


def yozilish(holat=HOLAT.FAOL, faol_guruh=True, archived=False, **extra):
    return SimpleNamespace(
        holat=holat,
        boshlangan=date(2026, 9, 1),
        tugagan=None,
        chegirma=Decimal(0),
        guruh=SimpleNamespace(faol=faol_guruh),
        oquvchi=oquvchi(archived=archived),
        **extra,
    )


class YozilishServiceFakeTests(SimpleTestCase):
    def test_enroll_soat_orqali_sanani_qoyadi(self):
        repo = FakeYozilishRepo()
        fake_service(repo).enroll(SimpleNamespace(faol=True), oquvchi())
        self.assertEqual(repo.added[0]["boshlangan"], BUGUN)

    def test_enroll_rad_etiladigan_holatlar(self):
        guruh = SimpleNamespace(faol=True)
        cases = {
            "arxivdagi guruh": (SimpleNamespace(faol=False), oquvchi(), None),
            "arxivdagi o'quvchi": (guruh, oquvchi(archived=True), None),
            "takroriy": (guruh, oquvchi(), SimpleNamespace(holat=HOLAT.FAOL)),
            "to'xtatilgan": (guruh, oquvchi(), SimpleNamespace(holat=HOLAT.TOXTATILGAN)),
        }
        for name, (g, o, existing) in cases.items():
            with self.subTest(name), self.assertRaises(DomainError):
                fake_service(FakeYozilishRepo(existing=existing)).enroll(g, o)

    def test_takroriy_yozilish_maxsus_istisno(self):
        existing = SimpleNamespace(holat=HOLAT.FAOL)
        with self.assertRaises(DuplicateEnrollment):
            fake_service(FakeYozilishRepo(existing=existing)).enroll(
                SimpleNamespace(faol=True), oquvchi()
            )

    def test_enroll_many_hisobot(self):
        repo = FakeYozilishRepo(oquvchilar=[oquvchi(1), oquvchi(2, archived=True)])
        result = fake_service(repo).enroll_many(SimpleNamespace(faol=True), [1, 2, 2, 99])
        self.assertEqual(len(result.added), 1)
        self.assertEqual(len(result.skipped), 1)
        self.assertEqual(result.not_found, 1)

    def test_enroll_many_arxiv_guruhga_rad_etiladi(self):
        with self.assertRaises(DomainError):
            fake_service().enroll_many(SimpleNamespace(faol=False), [1])

    def test_holat_o_tishlari(self):
        service = fake_service()
        y = yozilish()
        service.pause(y)
        self.assertEqual(y.holat, HOLAT.TOXTATILGAN)
        with self.assertRaises(DomainError):
            service.pause(y)
        service.resume(y)
        self.assertEqual(y.holat, HOLAT.FAOL)
        with self.assertRaises(DomainError):
            service.resume(y)
        service.finish(y)
        self.assertEqual((y.holat, y.tugagan), (HOLAT.TUGAGAN, BUGUN))
        with self.assertRaises(DomainError):
            service.finish(y)

    def test_tugash_sanasi_boshlanishdan_oldin_emas(self):
        y = yozilish()
        y.boshlangan = date(2027, 1, 1)  # kelajakda boshlanadigan yozilish
        fake_service().finish(y)
        self.assertEqual(y.tugagan, date(2027, 1, 1))

    def test_davom_ettirish_shartlari(self):
        with self.assertRaises(DomainError):
            fake_service().resume(yozilish(HOLAT.TOXTATILGAN, faol_guruh=False))
        with self.assertRaises(DomainError):
            fake_service().resume(yozilish(HOLAT.TOXTATILGAN, archived=True))

    def test_chegirma(self):
        service = fake_service()
        y = yozilish()
        service.set_discount(y, "12.5")
        self.assertEqual(y.chegirma, Decimal("12.50"))
        service.set_discount(y, None)
        self.assertEqual(y.chegirma, Decimal("0.00"))
        for bad in ("101", "-1", "abc", "NaN"):
            with self.subTest(chegirma=bad), self.assertRaises(DomainError):
                service.set_discount(y, bad)

    def test_tugagan_yozilishga_chegirma_yoq(self):
        with self.assertRaises(DomainError):
            fake_service().set_discount(yozilish(HOLAT.TUGAGAN), "10")


# --- Haqiqiy baza bilan --------------------------------------------------------------------
class YozilishServiceDbTests(TestCase):
    def setUp(self):
        self.service = YozilishService(today=lambda: BUGUN)
        self.guruh = make_guruh()
        self.oquvchi = make_oquvchi()

    def test_enroll_va_takroriy_rad(self):
        y = self.service.enroll(self.guruh, self.oquvchi)
        self.assertEqual((y.holat, y.boshlangan), (HOLAT.FAOL, BUGUN))
        with self.assertRaises(DuplicateEnrollment):
            self.service.enroll(self.guruh, self.oquvchi)
        self.assertEqual(Yozilish.objects.count(), 1)

    def test_tugatgandan_keyin_qayta_yozish_tarixni_saqlaydi(self):
        first = self.service.enroll(self.guruh, self.oquvchi)
        self.service.finish(first)
        second = self.service.enroll(self.guruh, self.oquvchi)
        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual(Yozilish.objects.filter(oquvchi=self.oquvchi).count(), 2)

    def test_to_xtatilgan_bo_lsa_qayta_yozilmaydi(self):
        y = self.service.enroll(self.guruh, self.oquvchi)
        self.service.pause(y)
        with self.assertRaises(DomainError):
            self.service.enroll(self.guruh, self.oquvchi)
        self.assertEqual(Yozilish.objects.count(), 1)

    def test_enroll_many_mavjudlarga_tegmaydi(self):  # BIZ-07
        mavjud = [make_oquvchi(familiya=f"Eski{i}") for i in range(3)]
        for o in mavjud:
            self.service.enroll(self.guruh, o)
        yangi = [make_oquvchi(familiya=f"Yangi{i}") for i in range(2)]
        result = self.service.enroll_many(self.guruh, [o.pk for o in yangi] + [mavjud[0].pk])
        self.assertEqual(len(result.added), 2)
        self.assertEqual(len(result.skipped), 1)
        faol = Yozilish.objects.filter(guruh=self.guruh, holat=HOLAT.FAOL)
        self.assertEqual(faol.count(), 5)

    def test_saqlangan_o_zgarishlar(self):
        y = self.service.enroll(self.guruh, self.oquvchi)
        self.service.set_discount(y, "15")
        self.service.pause(y)
        y.refresh_from_db()
        self.assertEqual((y.holat, y.chegirma), (HOLAT.TOXTATILGAN, Decimal("15.00")))
        self.service.resume(y)
        self.service.finish(y)
        y.refresh_from_db()
        self.assertEqual((y.holat, y.tugagan), (HOLAT.TUGAGAN, BUGUN))

    def test_oquvchisi_bor_guruh_arxivlanmaydi(self):
        y = self.service.enroll(self.guruh, self.oquvchi)
        with self.assertRaises(DomainError):
            GuruhService().archive(self.guruh)
        self.service.finish(y)
        GuruhService().archive(self.guruh)
        self.guruh.refresh_from_db()
        self.assertFalse(self.guruh.faol)
        with self.assertRaises(DomainError):  # arxivdagi guruhga yozilib bo'lmaydi
            self.service.enroll(self.guruh, make_oquvchi(familiya="Boshqa"))


class FanGuruhServiceDbTests(TestCase):
    def test_fan_crud(self):
        service = FanService()
        fan = service.create({"nomi": "Kimyo"})
        service.update(fan, {"nomi": "Organik kimyo"})
        fan.refresh_from_db()
        self.assertEqual(fan.nomi, "Organik kimyo")
        with self.assertRaises(DomainError):  # katta-kichik harfsiz takror
            service.create({"nomi": "organik KIMYO"})
        service.update(fan, {"nomi": "ORGANIK kimyo"})  # o'zining nomiga o'zi to'sqinlik qilmaydi
        service.delete(fan)
        self.assertFalse(Fan.objects.exists())

    def test_guruhi_bor_fan_ochirilmaydi(self):
        guruh = make_guruh()
        with self.assertRaises(DomainError):
            FanService().delete(guruh.fan)
        self.assertTrue(Fan.objects.filter(pk=guruh.fan_id).exists())

    def test_guruh_yaratish_va_tahrirlash(self):
        fan, oqituvchi = make_fan("Ingliz"), make_oqituvchi("Dilshod")
        service = GuruhService()
        guruh = service.create(
            {"nomi": "E-1", "fan": fan, "oqituvchi": oqituvchi, "daraja": "katta", "narx": 100000}
        )
        service.update(guruh, {"narx": "120000", "kutish": True})
        guruh.refresh_from_db()
        self.assertEqual(guruh.narx, Decimal("120000"))
        self.assertTrue(guruh.kutish)
        self.assertTrue(Guruh.objects.filter(pk=guruh.pk, faol=True).exists())

    def test_yangi_arxivdagi_oqituvchi_tayinlanmaydi(self):
        guruh = make_guruh()
        arxiv = make_oqituvchi("Ketgan", faol=False)
        with self.assertRaises(DomainError):
            GuruhService().update(guruh, {"oqituvchi": arxiv})

    def test_tiklash(self):
        guruh = make_guruh()
        service = GuruhService()
        service.archive(guruh)
        service.restore(guruh)
        guruh.refresh_from_db()
        self.assertTrue(guruh.faol)
