"""Ko'chirish skriptining toza qismi (Django'siz): o'qish, reja, solishtirish, hisobot.

Soxta qoidalar (`Rules`) beriladi — shuning uchun bu testlar bazasiz va tez. Yuklash qismi
(`apply_plan`) — `test_apply_legacy_data.py`.
"""

import json
import re
import tempfile
import unittest
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from scripts import migrate_legacy_data as m

from .legacy_fixture import make_legacy_db

TODAY = date(2026, 12, 3)


def fake_phone(value):
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 9:
        digits = "998" + digits
    return "+" + digits if len(digits) == 12 and digits.startswith("998") else None


def fake_share(summa, foiz):
    return (Decimal(summa) * Decimal(foiz) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)


RULES = m.Rules(normalize_phone=fake_phone, share_for=fake_share)


class LegacyTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def plan(self, resolutions=None, *, tasdiq=False, **db_kwargs):
        path = make_legacy_db(self.dir / "db.sqlite3", **db_kwargs)
        data = m.read_legacy(path)
        res = m.Resolutions(resolutions or {})
        options = m.Options(TODAY, tasdiq, "Buxgalter A., 2026-12-03" if tasdiq else "")
        return data, m.build_plan(data, RULES, res, options)

    def blocking_codes(self, plan):
        return {i.kod for i in plan.issues.blocking}


class OyMatniTests(unittest.TestCase):
    def test_xato_yozilgan_va_inglizcha_nomlar(self):
        self.assertEqual(m.parse_oy("Decabr"), 12)
        self.assertEqual(m.parse_oy(" MAY "), 5)
        self.assertEqual(m.parse_oy("December"), 12)
        self.assertEqual(m.parse_oy("Sentyabr"), 9)
        self.assertIsNone(m.parse_oy("Yanvarr"))
        self.assertIsNone(m.parse_oy(None))

    def test_qolda_davr(self):
        self.assertEqual(m.parse_davr("2026-03"), date(2026, 3, 1))
        self.assertEqual(m.parse_davr("2026-03-17"), date(2026, 3, 1))
        self.assertIsNone(m.parse_davr("mart"))


class OqishTests(LegacyTestCase):
    def test_oqiydi_va_fayl_ozgarmaydi(self):
        path = make_legacy_db(self.dir / "db.sqlite3")
        before = m.sha256_of(path)
        data = m.read_legacy(path)
        self.assertEqual((len(data.oquvchilar), len(data.tolovlar), len(data.chiqimlar)), (2, 2, 1))
        self.assertEqual(data.tolovlar[0].sana, datetime(2025, 5, 6, 10, 0, tzinfo=UTC))
        self.assertEqual(m.sha256_of(path), before)

    def test_boshqa_baza_rad_etiladi(self):
        import sqlite3

        path = self.dir / "other.sqlite3"
        con = sqlite3.connect(path)
        try:
            con.execute("CREATE TABLE x (id INT)")
            con.commit()
        finally:
            con.close()
        with self.assertRaises(m.MigrationError):
            m.read_legacy(path)

    def test_fayl_yoq(self):
        with self.assertRaises(m.MigrationError):
            m.read_legacy(self.dir / "yoq.sqlite3")


class AsosiyReja(LegacyTestCase):
    def test_oddiy_holat_noaniqliksiz(self):
        data, plan = self.plan()
        self.assertEqual(plan.issues.blocking, [])
        guruh = plan.guruhlar[0]
        self.assertEqual((guruh.fan_id, guruh.oqituvchi_id, guruh.daraja), (1, 1, "katta"))
        self.assertEqual(len(plan.yozilishlar), 2)
        self.assertTrue(all(y.holat == "faol" for y in plan.yozilishlar))
        # boshlangan = birinchi to'lov sanasi (Toshkent)
        self.assertEqual(plan.yozilishlar[0].boshlangan, date(2025, 5, 6))

    def test_davr_oy_va_sana_yilidan(self):
        _, plan = self.plan()
        self.assertEqual({t.davr for t in plan.tolovlar}, {date(2025, 5, 1)})
        self.assertEqual(plan.chiqimlar[0].davr, date(2025, 12, 1))  # "Decabr" → dekabr
        # dekabr oyi may sanasidan 7 oy uzoqda: yil shubhali deb ogohlantiriladi
        self.assertIn("chiqim_davr_sanadan_uzoq", {i.kod for i in plan.issues.warnings})

    def test_ledger_hisoblangan_va_tolangan(self):
        _, plan = self.plan()
        turlar = [(r.turi, r.summa) for r in plan.ledger]
        self.assertEqual(turlar.count(("hisoblangan", Decimal(120000))), 2)
        self.assertIn(("tolangan", Decimal(-200000)), turlar)
        self.assertEqual(m.plan_totals(plan).balans[1], Decimal(40000))

    def test_telefon_normallashadi_yaroqsiz_saqlanadi(self):
        data, plan = self.plan()
        self.assertEqual(plan.oquvchilar[1].telefon, "+998901112255")
        data.oquvchilar[0] = data.oquvchilar[0].__class__(
            **{**data.oquvchilar[0].__dict__, "telefon": "abc"}
        )
        plan = m.build_plan(data, RULES, m.Resolutions(), m.Options(TODAY))
        self.assertEqual(plan.oquvchilar[0].telefon, "abc")
        self.assertIn("telefon_yaroqsiz", {i.kod for i in plan.issues.warnings})


class BalansFarqi(LegacyTestCase):
    def test_tasdiqsiz_tuzatish_yozilmaydi(self):
        _, plan = self.plan(maosh=568000)
        self.assertEqual(plan.tuzatish_taklifi, {1: Decimal(528000)})
        self.assertFalse(plan.tuzatish_qollandi)
        self.assertNotIn("tuzatish", {r.turi for r in plan.ledger})
        self.assertEqual(m.plan_totals(plan).balans[1], Decimal(40000))

    def test_tasdiqdan_keyin_bitta_tuzatish_va_balans_maoshga_teng(self):
        data, plan = self.plan(maosh=568000, tasdiq=True)
        rows = [r for r in plan.ledger if r.turi == "tuzatish"]
        self.assertEqual([(r.oqituvchi_id, r.summa) for r in rows], [(1, Decimal(528000))])
        self.assertIn("Buxgalter A.", rows[0].izoh)
        self.assertEqual(rows[0].davr, date(2026, 12, 1))
        self.assertEqual(m.plan_totals(plan).balans[1], Decimal(568000))
        checks = m.build_checks(m.legacy_totals(data), m.plan_totals(plan), m.plan_totals(plan).balans,
                                tuzatish_qollandi=True)  # fmt: skip
        self.assertFalse([c for c in checks if c.failed])

    def test_farq_yoq_bolsa_tuzatish_yoq(self):
        _, plan = self.plan(maosh=40000, tasdiq=True)
        self.assertEqual(plan.tuzatish_taklifi, {})
        self.assertNotIn("tuzatish", {r.turi for r in plan.ledger})


class Noaniqliklar(LegacyTestCase):
    def test_mavjud_bolmagan_fan_boglanishi_etiborga_olinmaydi(self):
        _, plan = self.plan(fan_guruh=[(1, 1), (2, 1)])  # (2 — mavjud bo'lmagan fan ham)
        self.assertEqual(self.blocking_codes(plan), set())  # mavjud bo'lmagani e'tiborga olinmaydi

    def test_fan_yoq_va_tolovdan_olinadi(self):
        _, plan = self.plan(fan_guruh=[])
        self.assertEqual(plan.guruhlar[0].fan_id, 1)
        self.assertIn("guruh_fan_tolovdan", {i.kod for i in plan.issues.warnings})

    def test_fan_aniq_emas_blokirovka(self):
        # ikkinchi fan qo'shamiz: guruh ikkala fanga bog'langan, to'lovlarda ham ikki xil fan
        path = make_legacy_db(self.dir / "db.sqlite3", fan_guruh=[(1, 1), (2, 1)])
        import sqlite3

        con = sqlite3.connect(path)
        con.execute("INSERT INTO appone_fan VALUES (2, 'Fizika')")
        con.commit()
        con.close()
        data = m.read_legacy(path)
        plan = m.build_plan(data, RULES, m.Resolutions(), m.Options(TODAY))
        self.assertEqual(self.blocking_codes(plan), {"guruh_fan"})
        template = plan.issues.resolution_template()
        self.assertEqual(template["guruh_fan"], {"1": None})
        # qaror bilan hal bo'ladi
        plan = m.build_plan(data, RULES, m.Resolutions({"guruh_fan": {"1": 2}}), m.Options(TODAY))
        self.assertEqual(plan.issues.blocking, [])
        self.assertEqual(plan.guruhlar[0].fan_id, 2)

    def test_qarorda_mavjud_bolmagan_fan(self):
        _, plan = self.plan({"guruh_fan": {"1": 99}})
        self.assertEqual(self.blocking_codes(plan), {"guruh_fan_yoq"})

    def test_oqituvchi_tolovsiz_yagona_ustoz_taxmini(self):
        _, plan = self.plan(tolovlar=[], chiqimlar=[], maosh=0)
        self.assertEqual(plan.guruhlar[0].oqituvchi_id, 1)
        self.assertIn("guruh_oqituvchi_taxmin", {i.kod for i in plan.issues.warnings})

    def test_oqituvchi_aniq_emas(self):
        path = make_legacy_db(self.dir / "db.sqlite3", tolovlar=[], chiqimlar=[], maosh=0)
        import sqlite3

        con = sqlite3.connect(path)
        con.execute("INSERT INTO appone_oqituvchi VALUES (2, 'Boshqa', '+998901234568', 0, 30)")
        con.execute("INSERT INTO appone_oqituvchi_fani VALUES (2, 2, 1)")
        con.commit()
        con.close()
        data = m.read_legacy(path)
        plan = m.build_plan(data, RULES, m.Resolutions(), m.Options(TODAY))
        self.assertEqual(self.blocking_codes(plan), {"guruh_oqituvchi"})
        plan = m.build_plan(
            data, RULES, m.Resolutions({"guruh_oqituvchi": {"1": 2}}), m.Options(TODAY)
        )
        self.assertEqual(plan.guruhlar[0].oqituvchi_id, 2)

    def test_oqituvchi_teng_sonli_tolov_blokirovka(self):
        path = make_legacy_db(
            self.dir / "db.sqlite3",
            tolovlar=[
                (1, 1, 300000, 1, 1, 1, "May", "2025-05-06 10:00:00"),
                (2, 2, 300000, 2, 1, 1, "May", "2025-05-07 10:00:00"),
            ],
            chiqimlar=[],
            maosh=0,
        )
        import sqlite3

        con = sqlite3.connect(path)
        con.execute("INSERT INTO appone_oqituvchi VALUES (2, 'Boshqa', '+998901234568', 0, 30)")
        con.commit()
        con.close()
        plan = m.build_plan(m.read_legacy(path), RULES, m.Resolutions(), m.Options(TODAY))
        self.assertEqual(self.blocking_codes(plan), {"guruh_oqituvchi"})

    def test_notanish_oy_va_qaror(self):
        tolovlar = [(1, 1, 300000, 1, 1, 1, "Mayy", "2025-05-06 10:00:00")]
        data, plan = self.plan(tolovlar=tolovlar, chiqimlar=[])
        self.assertEqual(self.blocking_codes(plan), {"tolov_davr_oy_notanish"})
        res = m.Resolutions({"tolov_davr": {"1": "2025-05"}})
        plan = m.build_plan(data, RULES, res, m.Options(TODAY))
        self.assertEqual(plan.issues.blocking, [])
        self.assertEqual(plan.tolovlar[0].davr, date(2025, 5, 1))

    def test_yaroqsiz_daraja_va_foiz(self):
        _, plan = self.plan(daraja="Super", foiz=150)
        self.assertEqual(self.blocking_codes(plan), {"guruh_daraja", "oqituvchi_foiz"})

    def test_nol_summa_blokirovka(self):
        tolovlar = [(1, 1, 0, 1, 1, 1, "May", "2025-05-06 10:00:00")]
        _, plan = self.plan(tolovlar=tolovlar, chiqimlar=[])
        self.assertEqual(self.blocking_codes(plan), {"tolov_summa"})


class TakroriyTolov(LegacyTestCase):
    TOLOVLAR = [
        (1, 1, 300000, 1, 1, 1, "May", "2025-05-06 10:00:00"),
        (2, 1, 300000, 1, 1, 1, "May", "2025-05-06 10:01:00"),  # qo'sh bosish (BIZ-11)
    ]

    def test_takror_blokirovka(self):
        _, plan = self.plan(tolovlar=self.TOLOVLAR, chiqimlar=[])
        self.assertEqual(self.blocking_codes(plan), {"tolov_takror"})
        self.assertEqual([t.legacy_id for t in plan.tolovlar], [1])

    def test_qaror_davrni_ozgartirish(self):
        _, plan = self.plan({"tolov_davr": {"2": "2025-06"}}, tolovlar=self.TOLOVLAR, chiqimlar=[])
        self.assertEqual(plan.issues.blocking, [])
        self.assertEqual(
            sorted(t.davr for t in plan.tolovlar), [date(2025, 5, 1), date(2025, 6, 1)]
        )

    def test_qaror_bekor_qilib_kochirish_balansni_buzmaydi(self):
        data, plan = self.plan(
            {"tolov_bekor": [2]}, tolovlar=self.TOLOVLAR, chiqimlar=[], maosh=120000
        )
        self.assertEqual(plan.issues.blocking, [])
        self.assertEqual(sum(t.bekor for t in plan.tolovlar), 1)
        turlar = [(r.turi, r.tolov_legacy_id, r.summa) for r in plan.ledger]
        self.assertIn(("hisoblangan", 2, Decimal(120000)), turlar)
        self.assertIn(("storno", 2, Decimal(-120000)), turlar)
        # takroriy to'lov balansga ta'sir qilmaydi: 1 ta amaldagi ulush
        self.assertEqual(m.plan_totals(plan).balans[1], Decimal(120000))
        # to'lovlar soni va jami eski bilan teng (bekor qilingani ham sanaladi)
        checks = m.build_checks(m.legacy_totals(data), m.plan_totals(plan), m.plan_totals(plan).balans,
                                tuzatish_qollandi=False)  # fmt: skip
        self.assertFalse([c for c in checks if c.failed])


class YozilishsizTolov(LegacyTestCase):
    def test_guruhdan_chiqib_ketgan_oquvchi_tugagan_yozilish_oladi(self):
        # BIZ-07: 2-o'quvchi guruh bog'lanishidan yo'qolgan, lekin to'lovi bor
        _, plan = self.plan(guruh_oquvchi=[(1, 1)])
        by_pair = {(y.oquvchi_id, y.guruh_id): y for y in plan.yozilishlar}
        self.assertEqual(by_pair[(1, 1)].holat, "faol")
        yopiq = by_pair[(2, 1)]
        self.assertEqual(
            (yopiq.holat, yopiq.boshlangan, yopiq.tugagan),
            ("tugagan", date(2025, 5, 7), date(2025, 5, 7)),
        )
        self.assertIn("yozilishsiz_tolov", {i.kod for i in plan.issues.warnings})

    def test_tolovsiz_azo_bugungi_sana_bilan(self):
        _, plan = self.plan(tolovlar=[], chiqimlar=[], maosh=0)
        self.assertEqual({y.boshlangan for y in plan.yozilishlar}, {TODAY})


class NarxFarqi(LegacyTestCase):
    def test_oylik_tulov_guruh_narxiga_mos_emas(self):
        _, plan = self.plan()
        self.assertEqual(plan.chegirma_farqi, [2])  # 250000 ≠ 300000 (BIZ-12), 1-o'quvchi mos


class HisobotTests(LegacyTestCase):
    def test_hisobot_shaxsiy_malumotsiz(self):
        data, plan = self.plan()
        totals = m.plan_totals(plan)
        checks = m.build_checks(
            m.legacy_totals(data), totals, totals.balans, tuzatish_qollandi=False
        )
        text = m.render_report(source=self.dir / "db.sqlite3", source_hash="abc", data=data, plan=plan,
                               checks=checks, mode="REJA", started=datetime(2026, 12, 3, tzinfo=UTC))  # fmt: skip
        for forbidden in (
            "Valiyev",
            "Aliyev",
            "+998901112233",
            "Chilonzor",
            "Yunusobod",
            "5-maktab",
            "Karim",
        ):
            self.assertNotIn(forbidden, text)
        self.assertIn("| To'lovlar soni | 2 | 2 | ✅ |", text)
        self.assertIn("Dilshod", text)  # o'qituvchi balansi jadvali buxgalter uchun

    def test_hujjatdagi_sonlar_faqat_malumot(self):
        data, plan = self.plan()
        totals = m.plan_totals(plan)
        checks = m.build_checks(
            m.legacy_totals(data), totals, totals.balans, tuzatish_qollandi=False
        )
        info = [c for c in checks if c.nomi.startswith("Hujjatdagi son")]
        self.assertEqual(len(info), 4)
        self.assertTrue(all(not c.majburiy for c in info))  # 399 ≠ 2 — xato emas, ogohlantirish
        self.assertFalse([c for c in checks if c.failed])

    def test_nomos_sonlar_majburiy_tekshiruvda_ushlanadi(self):
        data, plan = self.plan()
        totals = m.plan_totals(plan)
        totals.tolov_summa += 1
        checks = m.build_checks(
            m.legacy_totals(data), totals, totals.balans, tuzatish_qollandi=False
        )
        self.assertEqual([c.nomi for c in checks if c.failed], ["To'lovlar jami (so'm)"])

    def test_balans_ledgerga_mos_emas(self):
        data, plan = self.plan()
        totals = m.plan_totals(plan)
        checks = m.build_checks(
            m.legacy_totals(data), totals, {1: Decimal(1)}, tuzatish_qollandi=False
        )
        self.assertTrue([c for c in checks if c.failed])


class QarorlarFayli(LegacyTestCase):
    def test_notanish_kalit_va_ostki_chiziq(self):
        bad = self.dir / "q.json"
        bad.write_text(json.dumps({"guruh_fann": {}}), encoding="utf-8")
        with self.assertRaises(m.MigrationError):
            m.Resolutions.load(bad)
        good = self.dir / "g.json"
        good.write_text(
            json.dumps({"_yordam": "x", "tolov_bekor": [3], "guruh_fan": {"1": None}}),
            encoding="utf-8",
        )
        res = m.Resolutions.load(good)
        self.assertEqual(res.tolov_bekor(), {3})
        self.assertIsNone(res.value("guruh_fan", 1))  # null — e'tiborga olinmaydi

    def test_shablon_tolov_bekorni_oldindan_toldirmaydi(self):
        tolovlar = TakroriyTolov.TOLOVLAR
        _, plan = self.plan(tolovlar=tolovlar, chiqimlar=[])
        self.assertEqual(plan.issues.resolution_template()["tolov_bekor"], [])


class CLITests(LegacyTestCase):
    def test_reja_rejimi_chiqish_kodi_va_fayllar(self):
        path = make_legacy_db(
            self.dir / "db.sqlite3", fan_guruh=[], tolovlar=[], chiqimlar=[], maosh=0
        )
        # fanni ikkitaga bog'lab noaniqlik hosil qilamiz
        import sqlite3

        con = sqlite3.connect(path)
        con.execute("INSERT INTO appone_fan VALUES (2, 'Fizika')")
        con.executemany(
            "INSERT INTO appone_fan_guruh (fan_id, guruh_id) VALUES (?,?)", [(1, 1), (2, 1)]
        )
        con.commit()
        con.close()
        hisobot, shablon = self.dir / "h.md", self.dir / "s.json"
        before = m.sha256_of(path)
        # default_rules() Django'ga tayanadi; testda soxta qoidalarni joylaymiz
        original = m.default_rules
        m.default_rules = lambda: RULES
        self.addCleanup(setattr, m, "default_rules", original)
        code = m.main([str(path), "--hisobot", str(hisobot), "--qarorlar-shablon", str(shablon)])
        self.assertEqual(code, m.EXIT_MANUAL)
        self.assertTrue(hisobot.exists())
        self.assertEqual(json.loads(shablon.read_text(encoding="utf-8"))["guruh_fan"], {"1": None})
        self.assertEqual(m.sha256_of(path), before)  # eski baza o'zgarmadi

    def test_tuzatish_izohsiz_rad_etiladi(self):
        with self.assertRaises(SystemExit):
            m.parse_args(["x.sqlite3", "--tuzatish-tasdiqlangan"])

    def test_zaxira_nusxa_hash_bilan(self):
        path = make_legacy_db(self.dir / "db.sqlite3")
        target = m.backup_legacy(path, self.dir / "backups")
        self.assertEqual(m.sha256_of(target), m.sha256_of(path))
        self.assertTrue((self.dir / "backups" / ".gitignore").exists())
        self.assertTrue((self.dir / "backups" / f"{target.name}.sha256").exists())


if __name__ == "__main__":
    unittest.main()
