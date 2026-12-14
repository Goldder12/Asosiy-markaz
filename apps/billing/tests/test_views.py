from datetime import datetime
from decimal import Decimal
from uuid import uuid4

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape

from apps.billing.models import AuditJurnali, Chiqim, MaoshOperatsiyasi, Tolov
from apps.core.periods import Period
from apps.core.permissions import Role
from apps.core.testing import make_user
from apps.courses.services import YozilishService

from .factories import (
    DEC,
    balans,
    make_guruh,
    make_oquvchi,
    make_teacher,
    make_tolov,
    make_yozilish,
    payment_service,
)

DAVR = Period(2026, 12)


class BillingViewBase(TestCase):
    def setUp(self):
        self.kassir = make_user("kassir", Role.KASSIR)
        self.admin = make_user("admin", Role.ADMIN)
        self.guruh = make_guruh(narx=Decimal("300000"))
        self.oqituvchi = self.guruh.oqituvchi
        self.yozilish = make_yozilish(self.guruh, oquvchi=make_oquvchi("Sardor", "Karimov"))
        self.client.force_login(self.kassir)

    def accept(self, summa=300000, davr=DAVR, yozilish=None):
        return payment_service().accept(
            yozilish=yozilish or self.yozilish, davr=davr, summa=summa, qabul_qilgan=self.kassir
        )


class AccessTests(BillingViewBase):
    def urls(self):
        tolov = self.accept()
        return [
            reverse("billing:list"),
            reverse("billing:qarzdorlik"),
            reverse("billing:qabul", args=[self.yozilish.pk]),
            reverse("billing:chek", args=[tolov.uuid]),
            reverse("billing:maosh_list"),
            reverse("billing:payout", args=[self.oqituvchi.pk]),
        ]

    def test_kirmagan_loginga_yuboriladi(self):
        urls = self.urls()
        self.client.logout()
        for url in urls:
            with self.subTest(url=url):
                self.assertRedirects(
                    self.client.get(url),
                    f"{reverse('accounts:login')}?next={url}",
                    fetch_redirect_response=False,
                )

    def test_rolsiz_va_kuzatuvchi_403(self):
        urls = self.urls()
        for user in (make_user("rolsiz"), make_user("kuz", Role.KUZATUVCHI)):
            self.client.force_login(user)
            for url in urls:
                with self.subTest(user=user.username, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)

    def test_kuzatuvchi_post_qila_olmaydi(self):
        tolov = self.accept()
        self.client.force_login(make_user("kuz", Role.KUZATUVCHI))
        r = self.client.post(
            reverse("billing:qabul", args=[self.yozilish.pk]),
            {"davr": "2026-11", "summa": "100000"},
        )
        self.assertEqual(r.status_code, 403)
        r = self.client.post(reverse("billing:bekor", args=[tolov.pk]), {"sabab": "x"})
        self.assertEqual(r.status_code, 403)
        r = self.client.post(
            reverse("billing:payout", args=[self.oqituvchi.pk]),
            {"davr": "2026-12", "summa": "1000"},
        )
        self.assertEqual(r.status_code, 403)
        self.assertEqual(Tolov.objects.count(), 1)
        self.assertFalse(Tolov.objects.get().is_cancelled)
        self.assertEqual(Chiqim.objects.count(), 0)

    def test_admin_va_kassir_kira_oladi(self):
        urls = self.urls()
        for user in (self.admin, self.kassir):
            self.client.force_login(user)
            for url in urls:
                with self.subTest(user=user.username, url=url):
                    self.assertEqual(self.client.get(url).status_code, 200)


class QabulViewTests(BillingViewBase):
    def url(self, yozilish=None):
        return reverse("billing:qabul", args=[(yozilish or self.yozilish).pk])

    def test_get_narx_va_boshlangich_qiymat(self):
        r = self.client.get(self.url())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["kutilgan"], 300000)
        self.assertContains(r, "Karimov Sardor")
        self.assertEqual(r.context["form"].initial["summa"], 300000)

    def test_chegirma_hisobga_olinadi(self):
        YozilishService().set_discount(self.yozilish, Decimal("10"))
        r = self.client.get(self.url())
        self.assertEqual(r.context["kutilgan"], 270000)

    def test_davr_query_boshlangich_qiymat(self):
        r = self.client.get(self.url() + "?davr=2026-11")
        self.assertEqual(r.context["form"].initial["davr"], Period(2026, 11))
        r = self.client.get(self.url() + "?davr=nonsense")
        self.assertEqual(r.status_code, 200)

    def test_post_muvaffaqiyatli_chekka_yuboradi(self):
        r = self.client.post(self.url(), {"davr": "2026-12", "summa": "300000", "izoh": "naqd"})
        tolov = Tolov.objects.get()
        self.assertRedirects(
            r, reverse("billing:chek", args=[tolov.uuid]), fetch_redirect_response=False
        )
        self.assertEqual(tolov.summa, 300000)
        self.assertEqual(tolov.davr, DEC)
        self.assertEqual(tolov.qabul_qilgan, self.kassir)
        self.assertEqual(tolov.izoh, "naqd")
        self.assertEqual(balans(self.oqituvchi), 120000)
        self.assertEqual(AuditJurnali.objects.count(), 1)

    def test_qisman_tolov_ogohlantirish(self):
        r = self.client.post(self.url(), {"davr": "2026-12", "summa": "100000"}, follow=True)
        self.assertContains(r, escape("Qisman to'lov"))

    def test_takroriy_tolov_xato_va_toliq_sahifa(self):
        self.accept()
        r = self.client.post(self.url(), {"davr": "2026-12", "summa": "300000"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "allaqachon")
        # BUG-11: xatoda ham sahifa to'liq kontekst bilan chiziladi
        self.assertEqual(r.context["yozilish"], self.yozilish)
        self.assertIn("tolovlar", r.context)
        self.assertEqual(Tolov.objects.count(), 1)
        self.assertEqual(balans(self.oqituvchi), 120000)

    def test_noto_g_ri_summa_formada_xato(self):
        for summa in ("0", "-5", "abc", "10.5", ""):
            with self.subTest(summa=summa):
                r = self.client.post(self.url(), {"davr": "2026-12", "summa": summa})
                self.assertEqual(r.status_code, 200)
                self.assertTrue(r.context["form"].errors)
        self.assertEqual(Tolov.objects.count(), 0)

    def test_noto_g_ri_oy_formada_xato(self):
        for davr in ("", "2026-13", "dekabr", "1999-01"):
            with self.subTest(davr=davr):
                r = self.client.post(self.url(), {"davr": davr, "summa": "1000"})
                self.assertEqual(r.status_code, 200)
                self.assertIn("davr", r.context["form"].errors)
        self.assertEqual(Tolov.objects.count(), 0)

    def test_mavjud_bo_lmagan_yozilish_404(self):
        r = self.client.get(reverse("billing:qabul", args=[999999]))
        self.assertEqual(r.status_code, 404)
        r = self.client.post(
            reverse("billing:qabul", args=[999999]), {"davr": "2026-12", "summa": "1000"}
        )
        self.assertEqual(r.status_code, 404)

    def test_tugagan_yozilish_forma_korsatilmaydi_va_post_rad_etiladi(self):
        YozilishService().finish(self.yozilish)
        r = self.client.get(self.url())
        self.assertFalse(r.context["qabul_mumkin"])
        r = self.client.post(self.url(), {"davr": "2026-12", "summa": "300000"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "faol o'quvchi")
        self.assertEqual(Tolov.objects.count(), 0)

    def test_csrf_talab_qilinadi(self):
        from django.test import Client

        client = Client(enforce_csrf_checks=True)
        client.force_login(self.kassir)
        r = client.post(self.url(), {"davr": "2026-12", "summa": "300000"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(Tolov.objects.count(), 0)


class ChekViewTests(BillingViewBase):
    def test_chek_uuid_bilan(self):
        tolov = self.accept()
        r = self.client.get(reverse("billing:chek", args=[tolov.uuid]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Karimov Sardor")
        self.assertContains(r, escape("300 000 so'm"))
        self.assertNotContains(r, "BEKOR QILINGAN")

    def test_topilmagan_uuid_404(self):
        r = self.client.get(reverse("billing:chek", args=[uuid4()]))
        self.assertEqual(r.status_code, 404)

    def test_ketma_ket_id_bilan_ochilmaydi(self):
        tolov = self.accept()
        self.assertEqual(self.client.get(f"/tolovlar/{tolov.pk}/chek/").status_code, 404)

    def test_bekor_qilingan_chekda_belgilanadi(self):
        tolov = self.accept()
        payment_service().cancel(tolov, sabab="Xato", bekor_qilgan=self.admin)
        r = self.client.get(reverse("billing:chek", args=[tolov.uuid]))
        self.assertContains(r, "BEKOR QILINGAN")


class BekorViewTests(BillingViewBase):
    def url(self, tolov):
        return reverse("billing:bekor", args=[tolov.pk])

    def test_get_ruxsat_etilmaydi(self):
        tolov = self.accept()
        self.assertEqual(self.client.get(self.url(tolov)).status_code, 405)

    def test_sababsiz_bekor_qilinmaydi(self):
        tolov = self.accept()
        r = self.client.post(self.url(tolov), {"sabab": "  "}, follow=True)
        self.assertContains(r, "sababini kiriting")
        self.assertFalse(Tolov.objects.get(pk=tolov.pk).is_cancelled)
        self.assertEqual(balans(self.oqituvchi), 120000)

    def test_sabab_bilan_bekor_qilinadi(self):
        tolov = self.accept()
        r = self.client.post(self.url(tolov), {"sabab": "Xato o'quvchi"})
        self.assertRedirects(r, reverse("billing:list"), fetch_redirect_response=False)
        saved = Tolov.objects.get(pk=tolov.pk)
        self.assertTrue(saved.is_cancelled)
        self.assertEqual(saved.bekor_sababi, "Xato o'quvchi")
        self.assertEqual(saved.bekor_qilgan, self.kassir)
        self.assertEqual(balans(self.oqituvchi), 0)

    def test_ikkinchi_marta_xabar_beradi_500_emas(self):
        tolov = self.accept()
        self.client.post(self.url(tolov), {"sabab": "x"})
        r = self.client.post(self.url(tolov), {"sabab": "x"}, follow=True)
        self.assertContains(r, "allaqachon bekor qilingan")
        self.assertEqual(MaoshOperatsiyasi.objects.filter(turi="storno").count(), 1)

    def test_mavjud_bo_lmagan_404(self):
        r = self.client.post(reverse("billing:bekor", args=[999999]), {"sabab": "x"})
        self.assertEqual(r.status_code, 404)

    def test_royxatda_modal_va_tugma_faqat_amaldagi_uchun(self):
        tolov = self.accept()
        r = self.client.get(reverse("billing:list"))
        self.assertContains(r, self.url(tolov))
        self.assertContains(r, 'id="bekorModal"')


class RoyxatViewTests(BillingViewBase):
    def test_royxat_va_jami(self):
        self.accept(summa=300000)
        self.accept(summa=100000, davr=Period(2026, 11))
        r = self.client.get(reverse("billing:list"))
        self.assertEqual(r.context["jami"], {"jami": 400000, "soni": 2})
        self.assertEqual(len(r.context["tolovlar"]), 2)

    def test_bekor_qilinganlar_standart_korsatilmaydi(self):
        tolov = self.accept()
        payment_service().cancel(tolov, sabab="x", bekor_qilgan=self.admin)
        url = reverse("billing:list")
        self.assertEqual(len(self.client.get(url).context["tolovlar"]), 0)
        r = self.client.get(url, {"holat": "hammasi"})
        self.assertEqual(len(r.context["tolovlar"]), 1)
        self.assertEqual(r.context["jami"], {"jami": 0, "soni": 0})  # jamiga kirmaydi
        r = self.client.get(url, {"holat": "bekor"})
        self.assertEqual(len(r.context["tolovlar"]), 1)

    def test_qidiruv_familiya_va_ism_bo_yicha(self):
        """BUG-02: `oquvchi__familiya__icontains` — familiya bo'yicha ham topiladi."""
        self.accept()
        other = make_yozilish(make_guruh("Ing-1"), oquvchi=make_oquvchi("Vali", "Rahimov"))
        self.accept(yozilish=other)
        url = reverse("billing:list")
        for q, expected in [("Karimov", 1), ("karimov", 1), ("Sardor", 1), ("Rahimov", 1), ("", 2)]:
            with self.subTest(q=q):
                self.assertEqual(len(self.client.get(url, {"q": q}).context["tolovlar"]), expected)
        self.assertEqual(len(self.client.get(url, {"q": "Yo'q-bunaqa"}).context["tolovlar"]), 0)

    def test_oy_va_guruh_filtri(self):
        self.accept(davr=Period(2026, 12))
        self.accept(davr=Period(2026, 11))
        other_guruh = make_guruh("Ing-1")
        self.accept(yozilish=make_yozilish(other_guruh), davr=Period(2026, 12))
        url = reverse("billing:list")
        self.assertEqual(len(self.client.get(url, {"davr": "2026-11"}).context["tolovlar"]), 1)
        self.assertEqual(len(self.client.get(url, {"davr": "2026-12"}).context["tolovlar"]), 2)
        self.assertEqual(
            len(self.client.get(url, {"guruh": other_guruh.pk}).context["tolovlar"]), 1
        )

    def test_sana_oralig_i_ikkala_chegara_kiradi(self):
        """BUG-10: `gacha` kunining o'zi ham kiradi (23:59 gacha), keyingi kun 00:00 — kirmaydi."""
        yozuvlar = {
            "oldin": datetime(2026, 12, 1, 23, 59),
            "dan_boshi": datetime(2026, 12, 2, 0, 0),
            "gacha_oxiri": datetime(2026, 12, 3, 23, 59, 59),
            "keyin": datetime(2026, 12, 4, 0, 0),
        }
        for i, (nom, vaqt) in enumerate(yozuvlar.items(), start=1):
            make_tolov(
                self.yozilish,
                self.kassir,
                davr=Period(2026, i).first_day(),
                tolangan_vaqt=timezone.make_aware(vaqt),
                izoh=nom,
            )
        r = self.client.get(reverse("billing:list"), {"dan": "2026-12-02", "gacha": "2026-12-03"})
        self.assertEqual({t.izoh for t in r.context["tolovlar"]}, {"dan_boshi", "gacha_oxiri"})
        r = self.client.get(reverse("billing:list"), {"gacha": "2026-12-01"})
        self.assertEqual({t.izoh for t in r.context["tolovlar"]}, {"oldin"})
        r = self.client.get(reverse("billing:list"), {"dan": "2026-12-04"})
        self.assertEqual({t.izoh for t in r.context["tolovlar"]}, {"keyin"})

    def test_yaroqsiz_filtr_qiymatlari_500_bermaydi(self):
        self.accept()
        r = self.client.get(
            reverse("billing:list"),
            {
                "davr": "xx",
                "dan": "32.13.2026",
                "gacha": "abc",
                "guruh": "x",
                "holat": "zzz",
            },
        )
        self.assertEqual(r.status_code, 200)

    def test_tartib_yangisi_birinchi(self):
        self.accept(davr=Period(2026, 10))
        self.accept(davr=Period(2026, 11))
        tolovlar = list(self.client.get(reverse("billing:list")).context["tolovlar"])
        self.assertEqual(
            tolovlar, sorted(tolovlar, key=lambda t: (t.tolangan_vaqt, t.pk), reverse=True)
        )

    def test_so_rovlar_soni_qatorlarga_bog_liq_emas(self):
        """PERF-02: N+1 yo'q."""
        guruh = make_guruh("Katta")
        for i in range(30):
            y = make_yozilish(guruh, oquvchi=make_oquvchi(f"Ism{i}", f"Fam{i}"))
            self.accept(yozilish=y)
        with CaptureQueriesContext(connection) as ctx:
            r = self.client.get(reverse("billing:list"), {"limit": 50})
        self.assertEqual(r.status_code, 200)
        self.assertLessEqual(len(ctx), 15, [q["sql"][:80] for q in ctx.captured_queries])


class QarzdorlikViewTests(BillingViewBase):
    url = property(lambda self: reverse("billing:qarzdorlik"))

    def rows(self, **params):
        params.setdefault("davr", "2026-12")
        return self.client.get(self.url, params).context["report"]

    def test_tolamagan_qarzdor(self):
        report = self.rows()
        self.assertEqual(len(report.rows), 1)
        self.assertEqual(report.rows[0].kutilgan, 300000)
        self.assertEqual(report.rows[0].qarz, 300000)
        self.assertEqual(report.qarz, 300000)

    def test_chegirma_hisobga_olinadi(self):
        YozilishService().set_discount(self.yozilish, Decimal("10"))
        self.assertEqual(self.rows().rows[0].qarz, 270000)

    def test_to_liq_tolagan_qarzdor_emas(self):
        self.accept(summa=300000)
        self.assertEqual(self.rows().rows, [])
        report = self.rows(hammasi="on")
        self.assertEqual(len(report.rows), 1)
        self.assertEqual(report.rows[0].qarz, 0)

    def test_qisman_tolov_qoldiq_qarz(self):
        self.accept(summa=100000)
        row = self.rows().rows[0]
        self.assertEqual((row.kutilgan, row.tolangan, row.qarz), (300000, 100000, 200000))

    def test_bekor_qilingan_tolov_hisobga_olinmaydi(self):
        tolov = self.accept()
        payment_service().cancel(tolov, sabab="x", bekor_qilgan=self.admin)
        self.assertEqual(self.rows().rows[0].qarz, 300000)

    def test_boshqa_oydagi_tolov_hisobga_olinmaydi(self):
        self.accept(davr=Period(2026, 11))
        self.assertEqual(self.rows(davr="2026-12").rows[0].qarz, 300000)
        self.assertEqual(self.rows(davr="2026-11").rows, [])

    def test_ortiqcha_tolov_manfiy_qarz_bermaydi(self):
        self.accept(summa=500000)
        self.assertEqual(self.rows(hammasi="on").rows[0].qarz, 0)

    def test_faqat_faol_yozilishlar(self):
        paused = make_yozilish(self.guruh, oquvchi=make_oquvchi("A", "B"))
        YozilishService().pause(paused)
        finished = make_yozilish(self.guruh, oquvchi=make_oquvchi("C", "D"))
        YozilishService().finish(finished)
        self.assertEqual([r.yozilish.pk for r in self.rows().rows], [self.yozilish.pk])

    def test_keyinroq_boshlangan_yozilish_oldingi_oyda_qarzdor_emas(self):
        from datetime import date

        later = make_yozilish(
            self.guruh, oquvchi=make_oquvchi("Kech", "Kelgan"), boshlangan=date(2027, 2, 10)
        )
        self.assertNotIn(later.pk, [r.yozilish.pk for r in self.rows(davr="2027-01").rows])
        self.assertIn(later.pk, [r.yozilish.pk for r in self.rows(davr="2027-02").rows])

    def test_guruh_va_qidiruv_filtri(self):
        other = make_yozilish(make_guruh("Ing-1"), oquvchi=make_oquvchi("Vali", "Rahimov"))
        self.assertEqual(len(self.rows().rows), 2)
        self.assertEqual([r.yozilish.pk for r in self.rows(guruh=other.guruh_id).rows], [other.pk])
        self.assertEqual([r.yozilish.pk for r in self.rows(q="Rahimov").rows], [other.pk])

    def test_yaroqsiz_oy_joriy_oyga_tushadi(self):
        r = self.client.get(self.url, {"davr": "zzz"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["davr"], Period.today())

    def test_jami_filtrga_mos_barcha_qatorlar(self):
        for i in range(3):
            make_yozilish(self.guruh, oquvchi=make_oquvchi(f"N{i}", f"F{i}"))
        report = self.rows()
        self.assertEqual(report.qarz, 4 * 300000)
        r = self.client.get(self.url, {"davr": "2026-12", "limit": 10})
        self.assertEqual(r.context["page_obj"].paginator.count, 4)


class MaoshViewTests(BillingViewBase):
    def url(self, oqituvchi=None):
        return reverse("billing:payout", args=[(oqituvchi or self.oqituvchi).pk])

    def test_sahifa_hisoblangan_tolangan_qoldiq(self):
        self.accept()  # +120 000
        self.client.post(self.url(), {"davr": "2026-12", "summa": "50000"})
        r = self.client.get(self.url())
        self.assertEqual(r.context["jami"]["hisoblangan"], 120000)
        self.assertEqual(r.context["jami"]["tolangan"], -50000)
        self.assertEqual(r.context["jami"]["balans"], 70000)
        self.assertEqual(r.context["oylar"][0]["tolangan"], 50000)
        self.assertEqual(r.context["oylar"][0]["jami"], 70000)
        self.assertEqual(len(r.context["operatsiyalar"]), 2)

    def test_tolash_muvaffaqiyatli(self):
        self.accept()
        r = self.client.post(self.url(), {"davr": "2026-12", "summa": "100000", "izoh": "Avans"})
        self.assertRedirects(r, self.url(), fetch_redirect_response=False)
        chiqim = Chiqim.objects.get()
        self.assertEqual(
            (chiqim.summa, chiqim.tolagan, chiqim.izoh), (100000, self.kassir, "Avans")
        )
        self.assertEqual(balans(self.oqituvchi), 20000)

    def test_balansdan_oshiq_xato_va_toliq_sahifa(self):
        self.accept()
        r = self.client.post(self.url(), {"davr": "2026-12", "summa": "999999"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Balans yetarli emas")
        # BUG-11: xatoda ham jami/oylar/operatsiyalar yo'qolmaydi
        for key in ("oqituvchi", "jami", "oylar", "operatsiyalar"):
            self.assertIn(key, r.context)
        self.assertEqual(r.context["jami"]["balans"], 120000)
        self.assertEqual(Chiqim.objects.count(), 0)

    def test_noto_g_ri_summa_formada_xato(self):
        self.accept()
        for summa in ("0", "-1", "abc", ""):
            with self.subTest(summa=summa):
                r = self.client.post(self.url(), {"davr": "2026-12", "summa": summa})
                self.assertEqual(r.status_code, 200)
                self.assertTrue(r.context["form"].errors)
        self.assertEqual(Chiqim.objects.count(), 0)

    def test_arxivdagi_oqituvchi_sahifasi_ochiladi_va_404(self):
        self.oqituvchi.faol = False
        self.oqituvchi.save()
        self.assertEqual(self.client.get(self.url()).status_code, 200)
        self.assertEqual(self.client.get(reverse("billing:payout", args=[999999])).status_code, 404)

    def test_royxat_balans_bilan(self):
        self.accept()
        other = make_teacher("Bo'sh ustoz")
        r = self.client.get(reverse("billing:maosh_list"))
        balances = {o.pk: o.balans_summa for o in r.context["oqituvchilar"]}
        self.assertEqual(balances[self.oqituvchi.pk], 120000)
        self.assertIsNone(balances[other.pk])
        self.assertContains(r, escape("120 000 so'm"))

    def test_bekor_qilingandan_keyin_manfiy_ogohlantirish(self):
        tolov = self.accept()
        self.client.post(self.url(), {"davr": "2026-12", "summa": "100000"})
        payment_service().cancel(tolov, sabab="x", bekor_qilgan=self.admin)
        r = self.client.get(self.url())
        self.assertContains(r, "Qoldiq manfiy")
