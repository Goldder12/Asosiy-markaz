from django.test import Client, TestCase
from django.urls import reverse

from apps.core.permissions import Role
from apps.core.testing import make_user
from apps.students.models import Oquvchi


def make_oquvchi(ism="Ali", familiya="Valiyev", telefon="+998901234567", **extra):
    return Oquvchi.objects.create(
        ism=ism, familiya=familiya, maktab="1-maktab", telefon=telefon, **extra
    )


POST_DATA = {
    "ism": "Ali",
    "familiya": "Karimov",
    "maktab": "5-maktab",
    "manzil": "Toshkent",
    "telefon": "90 123-45-67",
    "ota_onasi": "",
    "ota_ona_telefon": "",
}


class AccessTests(TestCase):
    def setUp(self):
        self.oquvchi = make_oquvchi()

    def test_kirmagan_loginga_yuboriladi(self):
        url = reverse("students:list")
        response = self.client.get(url)
        self.assertRedirects(
            response, f"{reverse('accounts:login')}?next={url}", fetch_redirect_response=False
        )

    def test_rolsiz_403(self):
        self.client.force_login(make_user("rolsiz"))
        self.assertEqual(self.client.get(reverse("students:list")).status_code, 403)

    def test_kuzatuvchi_faqat_ko_radi(self):
        self.client.force_login(make_user("kuz", Role.KUZATUVCHI))
        self.assertEqual(self.client.get(reverse("students:list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("students:create")).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("students:update", args=[self.oquvchi.pk])).status_code, 403
        )
        response = self.client.post(reverse("students:archive", args=[self.oquvchi.pk]))
        self.assertEqual(response.status_code, 403)
        self.oquvchi.refresh_from_db()
        self.assertEqual(self.oquvchi.holat, Oquvchi.Holat.FAOL)

    def test_kuzatuvchi_amal_tugmalarini_ko_rmaydi(self):
        self.client.force_login(make_user("kuz2", Role.KUZATUVCHI))
        html = self.client.get(reverse("students:list")).content.decode()
        self.assertNotIn(reverse("students:create"), html)
        self.assertNotIn(reverse("students:archive", args=[self.oquvchi.pk]), html)

    def test_kassir_va_admin_o_zgartira_oladi(self):
        for role in (Role.KASSIR, Role.ADMIN):
            with self.subTest(role=role):
                self.client.force_login(make_user(f"u_{role}", role))
                self.assertEqual(self.client.get(reverse("students:create")).status_code, 200)


class ListSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for i in range(60):
            make_oquvchi(ism=f"Talaba{i:02d}", familiya="Test", telefon="+998900000000")
        # Familiya "Zzz" — tartibda oxirida (3-sahifada)
        cls.target = make_oquvchi(ism="Zafar", familiya="Zzz", telefon="+998901112233")
        cls.user = make_user("kassir", Role.KASSIR)

    def setUp(self):
        self.client.force_login(self.user)
        self.url = reverse("students:list")

    def test_paginatsiya(self):
        response = self.client.get(self.url)
        self.assertEqual(len(response.context["oquvchilar"]), 25)
        self.assertEqual(response.context["page_obj"].paginator.count, 61)
        self.assertNotContains(response, "Zzz")

    def test_qidiruv_butun_bazadan_topadi(self):
        response = self.client.get(self.url, {"q": "Zafar"})
        self.assertEqual([o.pk for o in response.context["oquvchilar"]], [self.target.pk])

    def test_ism_va_familiya_birga(self):
        response = self.client.get(self.url, {"q": "Zafar Zzz"})
        self.assertEqual([o.pk for o in response.context["oquvchilar"]], [self.target.pk])

    def test_telefon_bo_yicha_turli_yozuvda(self):
        for q in ("90 111", "+998 90 111 22 33", "1112233"):
            with self.subTest(q=q):
                response = self.client.get(self.url, {"q": q})
                self.assertEqual([o.pk for o in response.context["oquvchilar"]], [self.target.pk])

    def test_katta_kichik_harf(self):
        response = self.client.get(self.url, {"q": "zAfAr"})
        self.assertEqual(len(response.context["oquvchilar"]), 1)

    def test_topilmasa_xabar(self):
        response = self.client.get(self.url, {"q": "mavjudemas"})
        self.assertContains(response, "hech narsa topilmadi")

    def test_limit(self):
        response = self.client.get(self.url, {"limit": 10})
        self.assertEqual(len(response.context["oquvchilar"]), 10)
        response = self.client.get(self.url, {"limit": 7})  # ruxsat etilmagan — standart
        self.assertEqual(len(response.context["oquvchilar"]), 25)

    def test_notogri_sahifa_raqami_500_bermaydi(self):
        self.assertEqual(self.client.get(self.url, {"page": "abc"}).status_code, 404)
        self.assertEqual(self.client.get(self.url, {"page": 999}).status_code, 404)

    def test_notogri_holat_standartga_qaytadi(self):
        response = self.client.get(self.url, {"holat": "xato"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["holat"], "faol")


class CrudTests(TestCase):
    def setUp(self):
        self.client.force_login(make_user("kassir", Role.KASSIR))
        self.oquvchi = make_oquvchi()

    def test_qoshish(self):
        response = self.client.post(reverse("students:create"), POST_DATA)
        self.assertRedirects(response, reverse("students:list"))
        created = Oquvchi.objects.get(familiya="Karimov")
        self.assertEqual(created.telefon, "+998901234567")
        self.assertIsNone(created.ota_ona_telefon)
        self.assertEqual(created.holat, Oquvchi.Holat.FAOL)

    def test_qoshish_xato_formani_qaytaradi(self):
        response = self.client.post(reverse("students:create"), {**POST_DATA, "telefon": "abc"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("telefon", response.context["form"].errors)
        self.assertFalse(Oquvchi.objects.filter(familiya="Karimov").exists())

    def test_tahrirlash(self):
        url = reverse("students:update", args=[self.oquvchi.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(url, {**POST_DATA, "familiya": "Yangiyev"})
        self.assertRedirects(response, reverse("students:list"))
        self.oquvchi.refresh_from_db()
        self.assertEqual(self.oquvchi.familiya, "Yangiyev")

    def test_tahrirda_xato_saqlamaydi(self):
        url = reverse("students:update", args=[self.oquvchi.pk])
        response = self.client.post(url, {**POST_DATA, "ism": ""})
        self.assertEqual(response.status_code, 200)
        self.oquvchi.refresh_from_db()
        self.assertEqual(self.oquvchi.ism, "Ali")

    def test_mavjud_bo_lmagan_id_404(self):
        missing = 99999
        response = self.client.get(reverse("students:update", args=[missing]))
        self.assertEqual(response.status_code, 404)
        for name in ("archive", "restore"):
            response = self.client.post(reverse(f"students:{name}", args=[missing]))
            self.assertEqual(response.status_code, 404)


class ArchiveTests(TestCase):
    def setUp(self):
        self.client.force_login(make_user("kassir", Role.KASSIR))
        self.oquvchi = make_oquvchi()
        self.archive_url = reverse("students:archive", args=[self.oquvchi.pk])
        self.restore_url = reverse("students:restore", args=[self.oquvchi.pk])

    def test_arxivlash_faqat_post(self):
        self.assertEqual(self.client.get(self.archive_url).status_code, 405)
        self.oquvchi.refresh_from_db()
        self.assertEqual(self.oquvchi.holat, Oquvchi.Holat.FAOL)

    def test_arxivlash_csrf_talab_qiladi(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(make_user("admin2", Role.ADMIN))
        self.assertEqual(client.post(self.archive_url).status_code, 403)
        self.oquvchi.refresh_from_db()
        self.assertEqual(self.oquvchi.holat, Oquvchi.Holat.FAOL)

    def test_arxivlash_ochirmaydi(self):
        response = self.client.post(self.archive_url)
        self.assertRedirects(response, reverse("students:list"))
        self.oquvchi.refresh_from_db()
        self.assertEqual(self.oquvchi.holat, Oquvchi.Holat.ARXIV)
        self.assertEqual(Oquvchi.objects.count(), 1)

    def test_arxivdagi_standart_royxatda_korinmaydi(self):
        self.client.post(self.archive_url)
        url = reverse("students:list")
        self.assertEqual(len(self.client.get(url).context["oquvchilar"]), 0)
        self.assertEqual(len(self.client.get(url, {"holat": "arxiv"}).context["oquvchilar"]), 1)
        self.assertEqual(len(self.client.get(url, {"holat": "hammasi"}).context["oquvchilar"]), 1)

    def test_tiklash(self):
        self.client.post(self.archive_url)
        self.assertEqual(self.client.get(self.restore_url).status_code, 405)
        response = self.client.post(self.restore_url)
        self.assertRedirects(response, reverse("students:list"))
        self.oquvchi.refresh_from_db()
        self.assertEqual(self.oquvchi.holat, Oquvchi.Holat.FAOL)

    def test_ikki_marta_arxivlash_500_bermaydi(self):
        self.client.post(self.archive_url)
        response = self.client.post(self.archive_url)
        self.assertRedirects(response, reverse("students:list"))
