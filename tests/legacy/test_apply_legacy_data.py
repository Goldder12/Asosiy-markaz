"""Ko'chirishning yuklash qismi (`apply_plan`): haqiqiy qoidalar va bazada tekshiriladi.

Eski baza — `legacy_fixture` (to'qima qiymatlar). Natija eski bilan solishtiriladi.
"""

import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.test import TestCase

from apps.billing.models import Chiqim, MaoshOperatsiyasi, Tolov
from apps.core.permissions import Role
from apps.core.testing import FixedClock, make_user
from apps.courses.models import Fan, Guruh, Yozilish
from apps.students.models import Oquvchi
from apps.teachers.models import Oqituvchi
from scripts import migrate_legacy_data as m

from .legacy_fixture import make_legacy_db

TODAY = date(2026, 12, 3)


class ApplyLegacyDataTests(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.user = make_user("ko'chiruvchi", Role.ADMIN)
        self.now = FixedClock().now()

    def prepare(self, resolutions=None, *, tasdiq=False, **db_kwargs):
        path = make_legacy_db(self.dir / "db.sqlite3", **db_kwargs)
        data = m.read_legacy(path)
        options = m.Options(TODAY, tasdiq, "Buxgalter A., 2026-12-03" if tasdiq else "")
        plan = m.build_plan(data, m.default_rules(), m.Resolutions(resolutions or {}), options)
        return m.legacy_totals(data), plan

    def apply(self, legacy, plan):
        return m.apply_plan(plan, legacy, user=self.user, now=self.now)

    def test_yuklash_eski_bilan_mos(self):
        legacy, plan = self.prepare()
        totals, checks = self.apply(legacy, plan)
        self.assertFalse([c for c in checks if c.failed])
        self.assertEqual(
            (
                Oquvchi.objects.count(),
                Guruh.objects.count(),
                Tolov.objects.count(),
                Chiqim.objects.count(),
            ),
            (2, 1, 2, 1),
        )
        self.assertEqual(totals.tolov_summa, Decimal(600000))
        self.assertEqual(Tolov.objects.get(pk=1).summa, 300000)

    def test_eski_idlar_saqlanadi_va_telefon_normallashadi(self):
        legacy, plan = self.prepare()
        self.apply(legacy, plan)
        self.assertEqual(Oquvchi.objects.get(pk=2).telefon, "+998901112255")
        guruh = Guruh.objects.get(pk=1)
        self.assertEqual((guruh.fan_id, guruh.oqituvchi_id, guruh.daraja), (1, 1, "katta"))
        # keyingi yozuvlar to'qnashmaydi (PostgreSQL'da ketma-ketlik yangilanadi)
        self.assertGreater(Fan.objects.create(nomi="Yangi fan").pk, 1)

    def test_yozilishlar_va_tolovlar_boglangan(self):
        legacy, plan = self.prepare()
        self.apply(legacy, plan)
        self.assertEqual(Yozilish.objects.filter(holat="faol").count(), 2)
        for tolov in Tolov.objects.all():
            self.assertEqual(tolov.yozilish.guruh_id, 1)
            self.assertEqual(tolov.davr, date(2025, 5, 1))
            self.assertEqual(tolov.qabul_qilgan, self.user)

    def test_balans_tuzatishsiz_hisobga_teng(self):
        legacy, plan = self.prepare(maosh=568000)
        self.apply(legacy, plan)
        oqituvchi = Oqituvchi.objects.get(pk=1)
        self.assertEqual(oqituvchi.balans, Decimal(40000))  # 240 000 hisoblangan − 200 000 chiqim
        self.assertFalse(MaoshOperatsiyasi.objects.filter(turi="tuzatish").exists())

    def test_balans_tasdiqdan_keyin_eski_maoshga_teng(self):
        legacy, plan = self.prepare(maosh=568000, tasdiq=True)
        self.apply(legacy, plan)
        self.assertEqual(Oqituvchi.objects.get(pk=1).balans, Decimal(568000))
        tuzatish = MaoshOperatsiyasi.objects.get(turi="tuzatish")
        self.assertEqual(tuzatish.summa, Decimal(528000))
        self.assertIn("Buxgalter A.", tuzatish.izoh)

    def test_ledger_tolov_va_chiqimga_boglangan(self):
        legacy, plan = self.prepare()
        self.apply(legacy, plan)
        hisoblangan = MaoshOperatsiyasi.objects.filter(turi="hisoblangan")
        self.assertEqual(hisoblangan.count(), 2)
        self.assertTrue(all(row.tolov_id for row in hisoblangan))
        tolangan = MaoshOperatsiyasi.objects.get(turi="tolangan")
        self.assertEqual(tolangan.summa, Decimal(-200000))
        self.assertEqual(tolangan.chiqim.summa, Decimal(200000))

    def test_bekor_qilingan_takroriy_tolov(self):
        tolovlar = [
            (1, 1, 300000, 1, 1, 1, "May", "2025-05-06 10:00:00"),
            (2, 1, 300000, 1, 1, 1, "May", "2025-05-06 10:01:00"),
        ]
        legacy, plan = self.prepare(
            {"tolov_bekor": [2]}, tolovlar=tolovlar, chiqimlar=[], maosh=120000
        )
        self.apply(legacy, plan)
        self.assertEqual(Tolov.objects.filter(bekor_qilingan__isnull=True).count(), 1)
        bekor = Tolov.objects.get(bekor_qilingan__isnull=False)
        self.assertEqual(bekor.bekor_qilgan, self.user)
        self.assertEqual(Oqituvchi.objects.get(pk=1).balans, Decimal(120000))

    def test_bosh_bolmagan_baza_rad_etiladi(self):
        legacy, plan = self.prepare()
        Fan.objects.create(nomi="Bor")
        with self.assertRaises(m.MigrationError):
            self.apply(legacy, plan)
        self.assertEqual(Oquvchi.objects.count(), 0)

    def test_noaniqlik_bilan_yuklanmaydi(self):
        legacy, plan = self.prepare(daraja="Super")
        self.assertTrue(plan.issues.blocking)
        with self.assertRaises(m.MigrationError):
            self.apply(legacy, plan)
        self.assertEqual(Guruh.objects.count(), 0)

    def test_nomos_solishtirish_hammasini_qaytaradi(self):
        legacy, plan = self.prepare()
        failing = [m.Check("Sinov", 1, 2, ok=False)]
        with mock.patch.object(m, "build_checks", return_value=failing):
            with self.assertRaises(m.MigrationError):
                self.apply(legacy, plan)
        for model in (Fan, Oqituvchi, Oquvchi, Guruh, Yozilish, Tolov, Chiqim, MaoshOperatsiyasi):
            self.assertEqual(model.objects.count(), 0, model.__name__)

    def test_foydalanuvchi_tanlash(self):
        with self.assertRaises(m.MigrationError):
            m.pick_user("yoq-foydalanuvchi")
        self.assertEqual(m.pick_user(self.user.username), self.user)
