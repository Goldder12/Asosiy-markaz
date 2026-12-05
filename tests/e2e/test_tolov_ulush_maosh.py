"""To'liq oqim (e2e): yozilish → to'lov → o'qituvchi ulushi → bekor qilish → maosh to'lash.

Hamma amal HTTP orqali (haqiqiy view, forma, rol, CSRF-siz test mijozi). Har qadamdan keyin
qabul mezoni tekshiriladi: `oqituvchi.balans == SUM(ledger)` va balans manfiy emas.
"""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.billing.models import AuditJurnali, Chiqim, MaoshOperatsiyasi, Tolov
from apps.billing.tests.factories import balans, ledger_sum
from apps.core.permissions import Role
from apps.core.testing import make_user
from apps.courses.models import Yozilish
from apps.courses.tests.factories import make_guruh, make_oquvchi

DAVR = "2026-12"


class ToliqOqimTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin", Role.ADMIN)
        self.kassir = make_user("kassir", Role.KASSIR)
        self.guruh = make_guruh(narx=Decimal("300000"))  # o'qituvchi foizi — 40 %
        self.oqituvchi = self.guruh.oqituvchi
        self.ali = make_oquvchi("Ali", "Valiyev")
        self.vali = make_oquvchi("Vali", "Aliyev")

    # -- yordamchilar -------------------------------------------------------------------
    def login(self, user):
        self.client.force_login(user)

    def enroll(self, *oquvchilar):
        return self.client.post(
            reverse("courses:oquvchi_qoshish", args=[self.guruh.pk]),
            {"oquvchilar": [o.pk for o in oquvchilar]},
        )

    def yozilish(self, oquvchi):
        return Yozilish.objects.get(oquvchi=oquvchi, guruh=self.guruh)

    def pay(self, oquvchi, summa, davr=DAVR):
        return self.client.post(
            reverse("billing:qabul", args=[self.yozilish(oquvchi).pk]),
            {"davr": davr, "summa": summa, "izoh": "naqd"},
        )

    def cancel(self, tolov, sabab="Summa xato kiritilgan"):
        return self.client.post(reverse("billing:bekor", args=[tolov.pk]), {"sabab": sabab})

    def payout(self, summa, davr=DAVR):
        return self.client.post(
            reverse("billing:payout", args=[self.oqituvchi.pk]), {"davr": davr, "summa": summa}
        )

    def assert_balance(self, expected):
        """Balans = jurnal yig'indisi (ikki mustaqil hisob) va kutilgan qiymatga teng."""
        self.assertEqual(balans(self.oqituvchi), Decimal(expected))
        self.assertEqual(ledger_sum(self.oqituvchi), Decimal(expected))
        self.assertGreaterEqual(balans(self.oqituvchi), 0)

    # -- asosiy senariy -----------------------------------------------------------------
    def test_yozilish_tolov_ulush_bekor_qayta_tolov_maosh(self):
        self.login(self.kassir)

        # 1. Guruhga yozish (alohida POST): ikkala o'quvchi faol yozilish oladi.
        self.enroll(self.ali, self.vali)
        self.assertEqual(Yozilish.objects.filter(guruh=self.guruh, holat="faol").count(), 2)
        self.assert_balance(0)

        # 2. Ikki to'lov → ulush 40 %: 120 000 + 120 000.
        r = self.pay(self.ali, 300000)
        tolov_ali = Tolov.objects.get(yozilish=self.yozilish(self.ali))
        self.assertRedirects(
            r, reverse("billing:chek", args=[tolov_ali.uuid]), fetch_redirect_response=False
        )
        self.pay(self.vali, 300000)
        self.assert_balance(240000)

        # 3. Chek ochiladi (ketma-ket ID emas, UUID bo'yicha).
        chek = self.client.get(reverse("billing:chek", args=[tolov_ali.uuid]))
        self.assertContains(chek, "Valiyev")

        # 4. Takroriy to'lov rad etiladi, balans o'zgarmaydi.
        r = self.pay(self.ali, 300000)
        self.assertContains(r, "allaqachon qabul qilingan")
        self.assertEqual(Tolov.objects.filter(bekor_qilingan__isnull=True).count(), 2)
        self.assert_balance(240000)

        # 5. Vali to'lovi xato edi: bekor (storno) — ulush qaytariladi, o'chirilmaydi.
        tolov_vali = Tolov.objects.get(yozilish=self.yozilish(self.vali))
        self.cancel(tolov_vali)
        tolov_vali.refresh_from_db()
        self.assertTrue(tolov_vali.is_cancelled)
        self.assertEqual(tolov_vali.bekor_qilgan, self.kassir)
        self.assert_balance(120000)
        self.assertEqual(Tolov.objects.count(), 2)  # hech narsa o'chmadi

        # 6. Qayta bekor qilish ulushni ikkinchi marta ayirmaydi.
        self.cancel(tolov_vali)
        self.assert_balance(120000)

        # 7. To'g'ri summa bilan qaytadan qabul: tahrir emas, yangi to'lov (ulush 100 000).
        self.pay(self.vali, 250000)
        self.assert_balance(220000)
        self.assertEqual(Tolov.objects.filter(yozilish=self.yozilish(self.vali)).count(), 2)

        # 8. Maosh to'lash: balansdan ayriladi, ledger'ga manfiy yozuv tushadi.
        r = self.payout(200000)
        self.assertRedirects(
            r, reverse("billing:payout", args=[self.oqituvchi.pk]), fetch_redirect_response=False
        )
        self.assert_balance(20000)
        chiqim = Chiqim.objects.get()
        self.assertEqual(chiqim.summa, 200000)
        self.assertEqual(chiqim.maosh_operatsiyasi.summa, Decimal(-200000))

        # 9. Balansdan oshiq to'lab bo'lmaydi (BIZ-02): rad etiladi, hech narsa o'zgarmaydi.
        r = self.payout(50000)
        self.assertContains(r, "Balans yetarli emas")
        self.assertEqual(Chiqim.objects.count(), 1)
        self.assert_balance(20000)

        # 10. Manfiy va nol summa forma darajasida rad etiladi.
        for bad in ("0", "-1000"):
            self.payout(bad)
            self.pay(self.ali, bad, davr="2027-01")
        self.assertEqual(Chiqim.objects.count(), 1)
        self.assertEqual(Tolov.objects.count(), 3)
        self.assert_balance(20000)

        # 11. Audit: har bir pul amali izlanadi (3 qabul + 1 bekor + 1 maosh).
        self.assertEqual(AuditJurnali.objects.count(), 5)
        self.assertEqual(
            sorted(AuditJurnali.objects.values_list("amal", flat=True)),
            sorted(["tolov_qabul"] * 3 + ["tolov_bekor", "maosh_tolash"]),
        )

    def test_ledger_yozuvlari_ozgarmas(self):
        self.login(self.kassir)
        self.enroll(self.ali)
        self.pay(self.ali, 300000)
        row = MaoshOperatsiyasi.objects.get()
        self.assertEqual((row.turi, row.summa), ("hisoblangan", Decimal(120000)))
        from apps.core.exceptions import ImmutableRecordError

        with self.assertRaises(ImmutableRecordError):
            row.delete()
        with self.assertRaises(ImmutableRecordError):
            MaoshOperatsiyasi.objects.filter(pk=row.pk).update(summa=1)

    # -- rollar -------------------------------------------------------------------------
    def test_kuzatuvchi_va_rolsiz_pul_amallariga_kira_olmaydi(self):
        self.login(self.kassir)
        self.enroll(self.ali)
        self.pay(self.ali, 300000)
        tolov = Tolov.objects.get()
        for user in (make_user("kuz", Role.KUZATUVCHI), make_user("rolsiz")):
            self.login(user)
            self.assertEqual(self.pay(self.ali, 100000, davr="2027-01").status_code, 403)
            self.assertEqual(self.cancel(tolov).status_code, 403)
            self.assertEqual(self.payout(1000).status_code, 403)
            self.assertEqual(self.client.get(reverse("billing:maosh_list")).status_code, 403)
            self.assertEqual(self.client.get(reverse("billing:list")).status_code, 403)
        tolov.refresh_from_db()
        self.assertFalse(tolov.is_cancelled)
        self.assertEqual(Tolov.objects.count(), 1)
        self.assertEqual(Chiqim.objects.count(), 0)

    def test_kirmagan_foydalanuvchi_loginga_yuboriladi(self):
        url = reverse("billing:payout", args=[self.oqituvchi.pk])
        self.assertRedirects(
            self.client.get(url),
            f"{reverse('accounts:login')}?next={url}",
            fetch_redirect_response=False,
        )
        self.assertEqual(self.client.post(url, {"davr": DAVR, "summa": 1000}).status_code, 302)
        self.assertEqual(Chiqim.objects.count(), 0)

    # -- ko'rinishlar -------------------------------------------------------------------
    def test_royxat_qarzdorlik_maosh_va_hisobot_sahifalari_ochiladi(self):
        self.login(self.admin)
        self.enroll(self.ali, self.vali)
        self.pay(self.ali, 300000)
        for name, args in (
            ("billing:list", []),
            ("billing:qarzdorlik", []),
            ("billing:maosh_list", []),
            ("billing:payout", [self.oqituvchi.pk]),
            ("reports:dashboard", []),
            ("courses:guruh_detail", [self.guruh.pk]),
        ):
            with self.subTest(url=name):
                self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200)
