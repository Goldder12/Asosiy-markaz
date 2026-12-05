from decimal import Decimal

from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.core.permissions import Role
from apps.core.testing import make_user
from apps.courses.models import Fan, Guruh, Yozilish
from apps.students.models import Oquvchi

from .factories import make_fan, make_guruh, make_oqituvchi, make_oquvchi, make_yozilish


def bulk_oquvchilar(count, prefix="Fam"):
    Oquvchi.objects.bulk_create(
        [
            Oquvchi(
                ism="Ism",
                familiya=f"{prefix}{i:03d}",
                maktab="1-maktab",
                telefon="+998901234567",
            )
            for i in range(count)
        ]
    )
    return list(Oquvchi.objects.filter(familiya__startswith=prefix).order_by("familiya"))


class AccessTests(TestCase):
    def setUp(self):
        self.guruh = make_guruh()
        self.yozilish = make_yozilish(self.guruh)
        self.urls = {
            "fan_list": reverse("courses:fan_list"),
            "guruh_list": reverse("courses:guruh_list"),
            "guruh_detail": reverse("courses:guruh_detail", args=[self.guruh.pk]),
        }

    def test_kirmagan_loginga_yuboriladi(self):
        for url in self.urls.values():
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertRedirects(
                    response,
                    f"{reverse('accounts:login')}?next={url}",
                    fetch_redirect_response=False,
                )

    def test_rolsiz_403(self):
        self.client.force_login(make_user("rolsiz"))
        for url in self.urls.values():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_kuzatuvchi_faqat_ko_radi(self):
        self.client.force_login(make_user("kuz", Role.KUZATUVCHI))
        for url in self.urls.values():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        forbidden_get = [
            reverse("courses:fan_create"),
            reverse("courses:guruh_create"),
            reverse("courses:guruh_update", args=[self.guruh.pk]),
            reverse("courses:oquvchilar", args=[self.guruh.pk]),
        ]
        for url in forbidden_get:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)
        args = [self.guruh.pk, self.yozilish.pk]
        forbidden_post = [
            reverse("courses:guruh_archive", args=[self.guruh.pk]),
            reverse("courses:oquvchi_qoshish", args=[self.guruh.pk]),
            reverse("courses:yozilish_pause", args=args),
            reverse("courses:yozilish_finish", args=args),
            reverse("courses:yozilish_discount", args=args),
        ]
        for url in forbidden_post:
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url).status_code, 403)
        self.yozilish.refresh_from_db()
        self.assertEqual(self.yozilish.holat, Yozilish.Holat.FAOL)

    def test_kassir_o_quvchi_qo_sha_oladi_lekin_tuzilma_va_chegirmaga_ruxsat_yoq(self):
        self.client.force_login(make_user("kassir", Role.KASSIR))
        args = [self.guruh.pk, self.yozilish.pk]
        picker = reverse("courses:oquvchilar", args=[self.guruh.pk])
        self.assertEqual(self.client.get(picker).status_code, 200)
        self.assertEqual(self.client.get(reverse("courses:guruh_create")).status_code, 403)
        self.assertEqual(self.client.get(reverse("courses:fan_create")).status_code, 403)
        archive = reverse("courses:guruh_archive", args=[self.guruh.pk])
        self.assertEqual(self.client.post(archive).status_code, 403)
        response = self.client.post(
            reverse("courses:yozilish_discount", args=args), {"chegirma": "50"}
        )
        self.assertEqual(response.status_code, 403)
        self.yozilish.refresh_from_db()
        self.assertEqual(self.yozilish.chegirma, 0)
        response = self.client.post(reverse("courses:yozilish_pause", args=args))
        self.assertEqual(response.status_code, 302)
        self.yozilish.refresh_from_db()
        self.assertEqual(self.yozilish.holat, Yozilish.Holat.TOXTATILGAN)


class FanViewTests(TestCase):
    def setUp(self):
        self.client.force_login(make_user("admin", Role.ADMIN))

    def test_royxat_va_guruhlar_soni(self):
        guruh = make_guruh("A-1")
        make_guruh("A-2", fan=guruh.fan, oqituvchi=guruh.oqituvchi)
        response = self.client.get(reverse("courses:fan_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["fanlar"][0].guruhlar_soni, 2)

    def test_qoshish_va_takroriy_nom(self):
        url = reverse("courses:fan_create")
        self.assertRedirects(self.client.post(url, {"nomi": "Kimyo"}), reverse("courses:fan_list"))
        self.assertTrue(Fan.objects.filter(nomi="Kimyo").exists())
        response = self.client.post(url, {"nomi": "KIMYO"})  # katta-kichik harfsiz takror
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Fan.objects.count(), 1)

    def test_tahrirlash(self):
        fan = make_fan("Fizika")
        url = reverse("courses:fan_update", args=[fan.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(url, {"nomi": "Astronomiya"})
        self.assertRedirects(response, reverse("courses:fan_list"))
        fan.refresh_from_db()
        self.assertEqual(fan.nomi, "Astronomiya")

    def test_ochirish_faqat_post(self):
        fan = make_fan("Fizika")
        url = reverse("courses:fan_delete", args=[fan.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertTrue(Fan.objects.filter(pk=fan.pk).exists())
        client = Client(enforce_csrf_checks=True)
        client.force_login(make_user("admin2", Role.ADMIN))
        self.assertEqual(client.post(url).status_code, 403)
        self.assertRedirects(self.client.post(url), reverse("courses:fan_list"))
        self.assertFalse(Fan.objects.filter(pk=fan.pk).exists())

    def test_guruhi_bor_fan_ochirilmaydi(self):
        guruh = make_guruh()
        response = self.client.post(reverse("courses:fan_delete", args=[guruh.fan.pk]), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Fan.objects.filter(pk=guruh.fan.pk).exists())
        self.assertTrue(Guruh.objects.filter(pk=guruh.pk).exists())
        self.assertTrue(any("guruhlar bor" in str(m) for m in response.context["messages"]))

    def test_mavjud_bo_lmagan_id_404(self):  # BUG-09
        update = reverse("courses:fan_update", args=[99999])
        delete = reverse("courses:fan_delete", args=[99999])
        self.assertEqual(self.client.get(update).status_code, 404)
        self.assertEqual(self.client.post(delete).status_code, 404)

    def test_qidiruv(self):
        make_fan("Matematika")
        make_fan("Fizika")
        found = self.client.get(reverse("courses:fan_list"), {"q": "fiz"}).context["fanlar"]
        self.assertEqual([f.nomi for f in found], ["Fizika"])


class GuruhViewTests(TestCase):
    def setUp(self):
        self.client.force_login(make_user("admin", Role.ADMIN))
        self.fan = make_fan("Ingliz tili")
        self.oqituvchi = make_oqituvchi("Dilshod")
        self.data = {
            "nomi": "Ingliz-1",
            "fan": self.fan.pk,
            "oqituvchi": self.oqituvchi.pk,
            "daraja": "orta",
            "narx": "250000",
        }

    def test_yaratish_tafsilotga_yuboradi(self):
        response = self.client.post(reverse("courses:guruh_create"), self.data)
        guruh = Guruh.objects.get(nomi="Ingliz-1")
        self.assertRedirects(response, reverse("courses:guruh_detail", args=[guruh.pk]))
        self.assertEqual((guruh.fan, guruh.oqituvchi), (self.fan, self.oqituvchi))
        self.assertEqual(guruh.narx, Decimal("250000"))
        self.assertTrue(guruh.faol)
        self.assertFalse(guruh.kutish)

    def test_fan_va_oqituvchi_majburiy(self):  # qabul mezoni 1
        url = reverse("courses:guruh_create")
        for name in ("fan", "oqituvchi"):
            with self.subTest(maydon=name):
                response = self.client.post(url, {**self.data, name: ""})
                self.assertEqual(response.status_code, 200)
                self.assertIn(name, response.context["form"].errors)
        self.assertFalse(Guruh.objects.exists())

    def test_takroriy_guruh_nomi(self):
        make_guruh("Ingliz-1")
        url = reverse("courses:guruh_create")
        response = self.client.post(url, {**self.data, "nomi": "ingliz-1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Guruh.objects.count(), 1)

    def test_tahrirlash(self):
        guruh = make_guruh("Eski", fan=self.fan, oqituvchi=self.oqituvchi)
        url = reverse("courses:guruh_update", args=[guruh.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        data = {**self.data, "nomi": "Yangi", "narx": "300000", "kutish": "on"}
        response = self.client.post(url, data)
        self.assertRedirects(response, reverse("courses:guruh_detail", args=[guruh.pk]))
        guruh.refresh_from_db()
        self.assertEqual((guruh.nomi, guruh.narx, guruh.kutish), ("Yangi", Decimal("300000"), True))

    def test_mavjud_bo_lmagan_id_404(self):  # BUG-09
        for name in ("guruh_detail", "guruh_update", "oquvchilar"):
            with self.subTest(name=name):
                url = reverse(f"courses:{name}", args=[99999])
                self.assertEqual(self.client.get(url).status_code, 404)
        for name in ("guruh_archive", "guruh_restore", "oquvchi_qoshish"):
            with self.subTest(name=name):
                url = reverse(f"courses:{name}", args=[99999])
                self.assertEqual(self.client.post(url).status_code, 404)

    def test_arxivlash_faqat_post_va_tiklash(self):  # SEC-02
        guruh = make_guruh()
        archive = reverse("courses:guruh_archive", args=[guruh.pk])
        restore = reverse("courses:guruh_restore", args=[guruh.pk])
        list_url = reverse("courses:guruh_list")
        self.assertEqual(self.client.get(archive).status_code, 405)
        self.assertRedirects(self.client.post(archive), list_url)
        guruh.refresh_from_db()
        self.assertFalse(guruh.faol)
        self.assertEqual(Guruh.objects.count(), 1)  # o'chirilmaydi
        self.assertEqual(len(self.client.get(list_url).context["guruhlar"]), 0)
        self.assertEqual(len(self.client.get(list_url, {"holat": "arxiv"}).context["guruhlar"]), 1)
        self.assertRedirects(self.client.post(restore), list_url)
        guruh.refresh_from_db()
        self.assertTrue(guruh.faol)

    def test_oquvchisi_bor_guruh_arxivlanmaydi(self):
        guruh = make_guruh()
        make_yozilish(guruh)
        self.client.post(reverse("courses:guruh_archive", args=[guruh.pk]))
        guruh.refresh_from_db()
        self.assertTrue(guruh.faol)

    def test_qidiruv_guruh_fan_oqituvchi_boyicha(self):
        make_guruh("Mat-1", fan=make_fan("Matematika"), oqituvchi=make_oqituvchi("Zokir"))
        make_guruh("Fiz-1", fan=make_fan("Fizika"), oqituvchi=make_oqituvchi("Sardor"))
        url = reverse("courses:guruh_list")
        for q in ("Mat-1", "matematika", "zokir"):
            with self.subTest(q=q):
                found = self.client.get(url, {"q": q}).context["guruhlar"]
                self.assertEqual([g.nomi for g in found], ["Mat-1"])

    def test_royxat_so_rovlari_soni_qatorlarga_bog_liq_emas(self):  # PERF-01
        url = reverse("courses:guruh_list")

        def count_queries():
            with CaptureQueriesContext(connection) as ctx:
                self.assertEqual(self.client.get(url).status_code, 200)
            return len(ctx)

        guruh = make_guruh("G-0")
        make_yozilish(guruh)
        few = count_queries()
        for i in range(1, 8):
            g = make_guruh(f"G-{i}")
            for j in range(3):
                make_yozilish(g, make_oquvchi(familiya=f"F{i}{j}"))
        self.assertEqual(count_queries(), few)
        response = self.client.get(url)
        counts = {g.nomi: g.oquvchilar_soni for g in response.context["guruhlar"]}
        self.assertEqual(counts["G-0"], 1)
        self.assertEqual(counts["G-3"], 3)


class GuruhOquvchilarTests(TestCase):
    def setUp(self):
        self.client.force_login(make_user("admin", Role.ADMIN))
        self.guruh = make_guruh()
        self.add_url = reverse("courses:oquvchi_qoshish", args=[self.guruh.pk])
        self.detail_url = reverse("courses:guruh_detail", args=[self.guruh.pk])
        self.picker_url = reverse("courses:oquvchilar", args=[self.guruh.pk])

    def faol_ids(self):
        faol = Yozilish.objects.filter(guruh=self.guruh, holat="faol")
        return set(faol.values_list("oquvchi_id", flat=True))

    def test_ko_rinmagan_oquvchi_yo_qolmaydi(self):  # BIZ-07, qabul mezoni 2
        oquvchilar = bulk_oquvchilar(399)
        eski = oquvchilar[-30:]  # 1-sahifada ko'rinmaydigan (oxirgi) o'quvchilar
        for o in eski:
            make_yozilish(self.guruh, o)
        response = self.client.get(self.picker_url)
        self.assertEqual(len(response.context["oquvchilar"]), 25)
        shown = [o.pk for o in response.context["oquvchilar"]]
        self.assertTrue(set(shown).isdisjoint({o.pk for o in eski}))
        response = self.client.post(self.add_url, {"oquvchilar": shown[:2]})
        self.assertRedirects(response, self.detail_url)
        faol = self.faol_ids()
        self.assertEqual(len(faol), 32)
        self.assertTrue({o.pk for o in eski} <= faol)  # hech kim yo'qolmagan
        self.assertFalse(Yozilish.objects.exclude(holat="faol").exists())

    def test_belgilanmasa_hech_narsa_ozgarmaydi(self):
        make_yozilish(self.guruh)
        response = self.client.post(self.add_url, {})
        self.assertRedirects(response, self.picker_url)
        self.assertEqual(len(self.faol_ids()), 1)

    def test_yaroqsiz_id_500_bermaydi(self):
        o = make_oquvchi()
        response = self.client.post(
            self.add_url, {"oquvchilar": ["abc", "", str(10**30), "-4", str(o.pk), "99999"]}
        )
        self.assertRedirects(response, self.detail_url)
        self.assertEqual(self.faol_ids(), {o.pk})

    def test_takroriy_qo_shish_ikkilanmaydi(self):
        o = make_oquvchi()
        self.client.post(self.add_url, {"oquvchilar": [o.pk]})
        self.client.post(self.add_url, {"oquvchilar": [o.pk]})
        self.assertEqual(Yozilish.objects.filter(guruh=self.guruh, oquvchi=o).count(), 1)

    def test_arxivdagi_oquvchi_qo_shilmaydi(self):
        arxiv = make_oquvchi(familiya="Arxiv", holat=Oquvchi.Holat.ARXIV)
        self.client.post(self.add_url, {"oquvchilar": [arxiv.pk]})
        self.assertFalse(Yozilish.objects.exists())
        pool = self.client.get(self.picker_url).context["oquvchilar"]
        self.assertNotIn(arxiv, pool)

    def test_arxivdagi_guruhga_qo_shilmaydi(self):
        o = make_oquvchi()
        Guruh.objects.filter(pk=self.guruh.pk).update(faol=False)
        self.client.post(self.add_url, {"oquvchilar": [o.pk]})
        self.assertFalse(Yozilish.objects.exists())

    def test_qo_shish_faqat_post_va_csrf(self):
        self.assertEqual(self.client.get(self.add_url).status_code, 405)
        client = Client(enforce_csrf_checks=True)
        client.force_login(make_user("admin2", Role.ADMIN))
        response = client.post(self.add_url, {"oquvchilar": [make_oquvchi().pk]})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Yozilish.objects.exists())

    def test_tanlash_sahifasi_qidiruvi_butun_bazadan(self):
        bulk_oquvchilar(60)
        target = make_oquvchi(ism="Zokir", familiya="Zohidov")
        self.assertNotIn(target, self.client.get(self.picker_url).context["oquvchilar"])
        found = self.client.get(self.picker_url, {"q": "zokir zohidov"}).context["oquvchilar"]
        self.assertEqual([o.pk for o in found], [target.pk])

    def test_tanlash_sahifasi_so_rovlari_soni_o_quvchilarga_bog_liq_emas(self):  # PERF-01
        def count_queries():
            with CaptureQueriesContext(connection) as ctx:
                response = self.client.get(self.picker_url, {"limit": "100"})
                self.assertEqual(response.status_code, 200)
            return len(ctx)

        few_students = bulk_oquvchilar(3, prefix="A")
        for o in few_students:
            make_yozilish(self.guruh, o)
        few = count_queries()
        for o in bulk_oquvchilar(80, prefix="B"):
            make_yozilish(self.guruh, o)
        self.assertEqual(count_queries(), few)

    def test_tanlash_sahifasida_guruhdagilar_belgilanadi(self):
        member = make_oquvchi(familiya="Aaa")
        make_yozilish(self.guruh, member)
        response = self.client.get(self.picker_url)
        self.assertIn(member.pk, response.context["enrolled_ids"])
        self.assertContains(response, "Guruhda")

    def test_tafsilot_sahifasi_qidiruv_va_holat(self):
        a = make_yozilish(self.guruh, make_oquvchi(familiya="Aliyev"))
        b = make_yozilish(self.guruh, make_oquvchi(familiya="Botirov"))
        Yozilish.objects.filter(pk=b.pk).update(holat="tugagan")
        listed = self.client.get(self.detail_url).context["yozilishlar"]
        self.assertEqual([y.pk for y in listed], [a.pk])
        listed = self.client.get(self.detail_url, {"holat": "hammasi"}).context["yozilishlar"]
        self.assertEqual(len(listed), 2)
        params = {"holat": "hammasi", "q": "botir"}
        listed = self.client.get(self.detail_url, params).context["yozilishlar"]
        self.assertEqual([y.pk for y in listed], [b.pk])
        listed = self.client.get(self.detail_url, {"holat": "xato"}).context["yozilishlar"]
        self.assertEqual(len(listed), 1)  # yaroqsiz holat — standart (faol)


class YozilishActionTests(TestCase):
    def setUp(self):
        self.client.force_login(make_user("admin", Role.ADMIN))
        self.guruh = make_guruh()
        self.yozilish = make_yozilish(self.guruh)
        self.detail_url = reverse("courses:guruh_detail", args=[self.guruh.pk])

    def url(self, name, yozilish=None):
        return reverse(f"courses:{name}", args=[self.guruh.pk, (yozilish or self.yozilish).pk])

    def holat(self):
        self.yozilish.refresh_from_db()
        return self.yozilish.holat

    def test_to_xtatish_davom_ettirish_tugatish(self):
        self.assertRedirects(self.client.post(self.url("yozilish_pause")), self.detail_url)
        self.assertEqual(self.holat(), "toxtatilgan")
        self.assertRedirects(self.client.post(self.url("yozilish_resume")), self.detail_url)
        self.assertEqual(self.holat(), "faol")
        self.assertRedirects(self.client.post(self.url("yozilish_finish")), self.detail_url)
        self.assertEqual(self.holat(), "tugagan")
        self.assertIsNotNone(self.yozilish.tugagan)
        self.assertEqual(Yozilish.objects.count(), 1)  # yozuv o'chirilmaydi

    def test_noto_g_ri_o_tish_xabar_beradi_500_emas(self):
        response = self.client.post(self.url("yozilish_resume"), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.holat(), "faol")
        self.assertTrue(list(response.context["messages"]))

    def test_amallar_faqat_post(self):
        for name in ("yozilish_pause", "yozilish_resume", "yozilish_finish", "yozilish_discount"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(self.url(name)).status_code, 405)

    def test_chegirma(self):
        url = self.url("yozilish_discount")
        self.assertRedirects(self.client.post(url, {"chegirma": "25"}), self.detail_url)
        self.yozilish.refresh_from_db()
        self.assertEqual(self.yozilish.chegirma, Decimal("25.00"))
        self.assertEqual(self.yozilish.chegirmali_narx, Decimal("225000"))
        for bad in ("101", "-5", "abc", ""):
            with self.subTest(chegirma=bad):
                self.client.post(url, {"chegirma": bad})
                self.yozilish.refresh_from_db()
                self.assertEqual(self.yozilish.chegirma, Decimal("25.00"))

    def test_boshqa_guruhning_yozilishi_404(self):
        boshqa = make_guruh("Boshqa")
        url = reverse("courses:yozilish_pause", args=[boshqa.pk, self.yozilish.pk])
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertEqual(self.holat(), "faol")
