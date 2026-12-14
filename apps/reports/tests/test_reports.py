"""Hisobotlar: xronologik oylar (BUG-13), bir xil davr, bekor qilingan to'lovlar hisobga olinmaydi,
guruh to'liqligi, ruxsatlar va JSON."""

from datetime import UTC, date, datetime
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.billing.tests.factories import make_guruh, make_oquvchi, make_yozilish, payment_service
from apps.core.periods import Period
from apps.core.permissions import Role
from apps.core.testing import FixedClock, make_user
from apps.courses.tests.factories import make_fan
from apps.reports.dashboard import DashboardBuilder
from apps.reports.forms import ReportFilterForm
from apps.reports.selectors import (
    GroupFillSelector,
    RevenueSelector,
    default_range,
    span,
)

DEC, NOV, OCT, SEP = Period(2026, 12), Period(2026, 11), Period(2026, 10), Period(2026, 9)


class ReportBase(TestCase):
    def setUp(self):
        self.kassir = make_user("kassir", Role.KASSIR)
        self.mat = make_fan("Matematika")
        self.fiz = make_fan("Fizika")
        self.g1 = make_guruh("Mat-1", fan=self.mat, narx=Decimal("300000"))
        self.g2 = make_guruh("Fiz-1", fan=self.fiz, narx=Decimal("200000"))
        start = date(2026, 1, 1)  # qarz hisoboti uchun: yozilish tanlangan oydan oldin boshlangan
        self.a = make_yozilish(self.g1, make_oquvchi("Ali", "Aliyev"), boshlangan=start)
        self.b = make_yozilish(self.g1, make_oquvchi("Vali", "Valiyev"), boshlangan=start)
        self.c = make_yozilish(self.g2, make_oquvchi("Gul", "Karimova"), boshlangan=start)

    def pay(self, yozilish, davr, summa):
        return payment_service().accept(
            yozilish=yozilish, davr=davr, summa=summa, qabul_qilgan=self.kassir
        )


class SelectorTests(ReportBase):
    def test_oylar_xronologik_va_bosh_oylar_nol(self):  # BUG-13
        self.pay(self.a, DEC, 300000)
        self.pay(self.a, SEP, 100000)  # alifbo tartibida "Dekabr" < "Sentyabr"; bizda — sana
        monthly = RevenueSelector().monthly(SEP, DEC)
        self.assertEqual([m.davr for m in monthly], [SEP, OCT, NOV, DEC])
        self.assertEqual([m.jami for m in monthly], [100000, 0, 0, 300000])
        self.assertEqual([m.soni for m in monthly], [1, 0, 0, 1])

    def test_barcha_kesimlar_bir_xil_davrni_oladi(self):
        self.pay(self.a, DEC, 300000)
        self.pay(self.c, DEC, 200000)
        self.pay(self.a, Period(2025, 1), 999)  # oraliqdan tashqari
        selector = RevenueSelector()
        totals = {
            "oy": sum(m.jami for m in selector.monthly(SEP, DEC)),
            "fan": sum(f.jami for f in selector.by_subject(SEP, DEC)),
            "guruh": sum(g.jami for g in selector.by_group(SEP, DEC)),
            "jami": selector.total(SEP, DEC)["jami"],
        }
        self.assertEqual(set(totals.values()), {Decimal(500000)})

    def test_guruh_va_fan_boyicha(self):
        self.pay(self.a, DEC, 300000)
        self.pay(self.b, DEC, 250000)
        self.pay(self.c, DEC, 200000)
        guruhlar = RevenueSelector().by_group(DEC, DEC)
        self.assertEqual(
            [(g.guruh, g.jami, g.soni) for g in guruhlar],
            [("Mat-1", Decimal(550000), 2), ("Fiz-1", Decimal(200000), 1)],
        )
        fanlar = RevenueSelector().by_subject(DEC, DEC)
        self.assertEqual([f.fan for f in fanlar], ["Matematika", "Fizika"])

    def test_bekor_qilingan_tolov_hisobga_olinmaydi(self):
        tolov = self.pay(self.a, DEC, 300000)
        payment_service().cancel(tolov, sabab="xato", bekor_qilgan=self.kassir)
        self.assertEqual(RevenueSelector().total(DEC, DEC), {"jami": Decimal(0), "soni": 0})
        self.assertEqual(RevenueSelector().by_group(DEC, DEC), [])

    def test_bugungi_tushum_toshkent_kuni(self):
        self.pay(self.a, DEC, 300000)  # tolangan_vaqt: haqiqiy hozir
        clock = FixedClock(datetime(2020, 1, 1, tzinfo=UTC))
        self.assertEqual(RevenueSelector(clock).for_day()["jami"], Decimal(0))

    def test_guruh_toliqligi(self):
        self.pay(self.a, DEC, 300000)  # to'liq
        self.pay(self.b, DEC, 150000)  # qisman
        rows = {r.guruh: r for r in GroupFillSelector().rows(DEC)}
        mat = rows["Mat-1"]
        self.assertEqual(
            (mat.oquvchilar, mat.tolagan, mat.kutilgan, mat.tolangan, mat.foiz),
            (2, 1, Decimal(600000), Decimal(450000), 75),
        )
        self.assertEqual((rows["Fiz-1"].oquvchilar, rows["Fiz-1"].foiz), (1, 0))

    def test_default_oraliq_12_oy(self):
        dan, gacha = default_range(FixedClock().today())
        self.assertEqual((dan, gacha, span(dan, gacha)), (Period(2026, 1), DEC, 12))


class FilterFormTests(TestCase):
    today = FixedClock().today()

    def resolve(self, **data):
        form = ReportFilterForm(data)
        form.is_valid()
        return form, form.resolved_range(self.today)

    def test_bosh_standart(self):
        _, (dan, gacha) = self.resolve()
        self.assertEqual((dan, gacha), (Period(2026, 1), DEC))

    def test_tanlangan_oraliq(self):
        form, rng = self.resolve(dan="2026-03", gacha="2026-05")
        self.assertTrue(form.is_valid())
        self.assertEqual(rng, (Period(2026, 3), Period(2026, 5)))

    def test_xato_oraliq_standartga_qaytadi(self):
        cases = (
            {"dan": "2026-05", "gacha": "2026-03"},
            {"dan": "2000-01", "gacha": "2026-12"},
            {"dan": "xato"},
        )
        for data in cases:
            form, rng = self.resolve(**data)
            self.assertFalse(form.is_valid(), data)
            self.assertEqual(rng, (Period(2026, 1), DEC))


class DashboardTests(ReportBase):
    def test_chart_data_json_ga_mos(self):
        self.pay(self.a, DEC, 300000)
        data = DashboardBuilder(clock=FixedClock()).build(SEP, DEC).chart_data()
        labels = ["Sentyabr 2026", "Oktyabr 2026", "Noyabr 2026", "Dekabr 2026"]
        self.assertEqual(data["oylik"]["labels"], labels)
        self.assertEqual(data["oylik"]["tushum"], [0, 0, 0, 300000])
        self.assertTrue(all(isinstance(v, int) for v in data["oylik"]["tushum"]))
        davr = {"dan": "2026-09", "gacha": "2026-12", "qarz_oyi": "Dekabr 2026"}
        self.assertEqual(data["davr"], davr)
        self.assertEqual(data["fan"]["labels"], ["Matematika"])
        self.assertIn("Mat-1", data["qarz"]["labels"])  # b to'lamagan


class ReportViewTests(ReportBase):
    def test_ruxsatlar(self):
        urls = [reverse("reports:dashboard"), reverse("reports:data")]
        for url in urls:
            self.client.logout()
            self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(make_user("kuz", Role.KUZATUVCHI))
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_dashboard_va_json(self):
        self.pay(self.a, DEC, 300000)
        self.client.force_login(self.kassir)
        params = {"dan": "2026-09", "gacha": "2026-12"}
        response = self.client.get(reverse("reports:dashboard"), params)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Guruh to'liqligi")
        self.assertContains(response, "reports-charts")

        data = self.client.get(reverse("reports:data"), params)
        self.assertEqual(data["Content-Type"], "application/json")
        self.assertEqual(data["Cache-Control"], "private, no-store")
        self.assertEqual(data.json()["oylik"]["tushum"][-1], 300000)

    def test_notogri_filtr_500_bermaydi(self):
        self.client.force_login(self.kassir)
        cases = ({"dan": "abc"}, {"gacha": "2026-99"}, {"dan": "2030-01", "gacha": "2026-01"})
        for params in cases:
            self.assertEqual(self.client.get(reverse("reports:dashboard"), params).status_code, 200)
            self.assertEqual(self.client.get(reverse("reports:data"), params).status_code, 200)
