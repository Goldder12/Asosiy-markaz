from decimal import Decimal

from django.test import Client, TestCase
from django.urls import reverse

from apps.core.permissions import Role
from apps.core.testing import make_user
from apps.teachers.models import Oqituvchi


def make_oqituvchi(ism="Dilshod", telefon="+998901234567", foiz=Decimal("40"), **extra):
    return Oqituvchi.objects.create(ism=ism, telefon=telefon, foiz=foiz, **extra)


POST_DATA = {"ism": "Sardor", "telefon": "93 111 22 33", "foiz": "30"}


class AccessTests(TestCase):
    def setUp(self):
        self.oqituvchi = make_oqituvchi()

    def test_kirmagan_loginga_yuboriladi(self):
        url = reverse("teachers:list")
        response = self.client.get(url)
        self.assertRedirects(
            response, f"{reverse('accounts:login')}?next={url}", fetch_redirect_response=False
        )

    def test_rolsiz_403(self):
        self.client.force_login(make_user("rolsiz"))
        self.assertEqual(self.client.get(reverse("teachers:list")).status_code, 403)

    def test_kuzatuvchi_va_kassir_faqat_ko_radi(self):
        for role in (Role.KUZATUVCHI, Role.KASSIR):
            with self.subTest(role=role):
                self.client.force_login(make_user(f"u_{role}", role))
                self.assertEqual(self.client.get(reverse("teachers:list")).status_code, 200)
                self.assertEqual(self.client.get(reverse("teachers:create")).status_code, 403)
                response = self.client.post(reverse("teachers:archive", args=[self.oqituvchi.pk]))
                self.assertEqual(response.status_code, 403)
        self.oqituvchi.refresh_from_db()
        self.assertTrue(self.oqituvchi.faol)

    def test_admin_o_zgartira_oladi(self):
        self.client.force_login(make_user("admin", Role.ADMIN))
        self.assertEqual(self.client.get(reverse("teachers:create")).status_code, 200)


class CrudTests(TestCase):
    def setUp(self):
        self.client.force_login(make_user("admin", Role.ADMIN))
        self.oqituvchi = make_oqituvchi()

    def test_royxat(self):
        response = self.client.get(reverse("teachers:list"))
        self.assertContains(response, "Dilshod")
        self.assertContains(response, "40%")

    def test_qoshish(self):
        response = self.client.post(reverse("teachers:create"), POST_DATA)
        self.assertRedirects(response, reverse("teachers:list"))
        created = Oqituvchi.objects.get(ism="Sardor")
        self.assertEqual(created.telefon, "+998931112233")
        self.assertEqual(created.foiz, Decimal("30"))
        self.assertTrue(created.faol)

    def test_bosh_foiz_bilan_qoshish_500_bermaydi(self):  # BUG-03
        response = self.client.post(reverse("teachers:create"), {**POST_DATA, "foiz": ""})
        self.assertRedirects(response, reverse("teachers:list"))
        self.assertEqual(Oqituvchi.objects.get(ism="Sardor").foiz, 0)

    def test_foiz_100_dan_katta_rad_etiladi(self):
        response = self.client.post(reverse("teachers:create"), {**POST_DATA, "foiz": "101"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("foiz", response.context["form"].errors)
        self.assertFalse(Oqituvchi.objects.filter(ism="Sardor").exists())

    def test_tahrirlash(self):
        url = reverse("teachers:update", args=[self.oqituvchi.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(url, {**POST_DATA, "ism": "Yangi Ism", "foiz": "55"})
        self.assertRedirects(response, reverse("teachers:list"))
        self.oqituvchi.refresh_from_db()
        self.assertEqual(self.oqituvchi.ism, "Yangi Ism")
        self.assertEqual(self.oqituvchi.foiz, Decimal("55"))

    def test_tahrir_sahifasida_maosh_maydoni_yoq(self):  # BIZ-03
        url = reverse("teachers:update", args=[self.oqituvchi.pk])
        self.assertNotContains(self.client.get(url), 'name="maosh"')

    def test_mavjud_bo_lmagan_id_404(self):
        missing = 99999
        response = self.client.get(reverse("teachers:update", args=[missing]))
        self.assertEqual(response.status_code, 404)
        for name in ("archive", "restore"):
            response = self.client.post(reverse(f"teachers:{name}", args=[missing]))
            self.assertEqual(response.status_code, 404)


class ArchiveAndSearchTests(TestCase):
    def setUp(self):
        self.client.force_login(make_user("admin", Role.ADMIN))
        self.oqituvchi = make_oqituvchi()
        self.archive_url = reverse("teachers:archive", args=[self.oqituvchi.pk])
        self.restore_url = reverse("teachers:restore", args=[self.oqituvchi.pk])
        self.list_url = reverse("teachers:list")

    def test_arxivlash_faqat_post(self):
        self.assertEqual(self.client.get(self.archive_url).status_code, 405)
        self.oqituvchi.refresh_from_db()
        self.assertTrue(self.oqituvchi.faol)

    def test_arxivlash_csrf_talab_qiladi(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(make_user("admin2", Role.ADMIN))
        self.assertEqual(client.post(self.archive_url).status_code, 403)
        self.oqituvchi.refresh_from_db()
        self.assertTrue(self.oqituvchi.faol)

    def test_arxivlash_va_tiklash(self):
        self.assertRedirects(self.client.post(self.archive_url), self.list_url)
        self.oqituvchi.refresh_from_db()
        self.assertFalse(self.oqituvchi.faol)
        self.assertEqual(Oqituvchi.objects.count(), 1)  # o'chirilmaydi
        self.assertEqual(len(self.client.get(self.list_url).context["oqituvchilar"]), 0)
        self.assertEqual(
            len(self.client.get(self.list_url, {"holat": "arxiv"}).context["oqituvchilar"]), 1
        )
        self.assertRedirects(self.client.post(self.restore_url), self.list_url)
        self.oqituvchi.refresh_from_db()
        self.assertTrue(self.oqituvchi.faol)

    def test_qidiruv_butun_bazadan(self):
        for i in range(40):
            make_oqituvchi(ism=f"Ustoz{i:02d}", telefon="+998900000000")
        target = make_oqituvchi(ism="Zokir", telefon="+998977778899")
        response = self.client.get(self.list_url)
        self.assertNotIn(target, response.context["oqituvchilar"])  # 1-sahifada yo'q
        for q in ("Zokir", "zokir", "97 777", "+998 97 777 88 99"):
            with self.subTest(q=q):
                found = self.client.get(self.list_url, {"q": q}).context["oqituvchilar"]
                self.assertEqual([o.pk for o in found], [target.pk])
