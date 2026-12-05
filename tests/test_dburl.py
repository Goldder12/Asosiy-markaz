"""`DATABASE_URL` tahlili (Django'siz, tez)."""

import unittest
from pathlib import Path

from config.dburl import parse_database_url

BASE = Path("/srv/markaz")


class ParseDatabaseUrlTests(unittest.TestCase):
    def test_postgres(self):
        cfg = parse_database_url("postgresql://markaz:sir@db.local:5433/asosiy", BASE)
        self.assertEqual(cfg["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(
            (cfg["NAME"], cfg["USER"], cfg["PASSWORD"], cfg["HOST"], cfg["PORT"]),
            ("asosiy", "markaz", "sir", "db.local", "5433"),
        )
        self.assertEqual(cfg["CONN_MAX_AGE"], 60)
        self.assertTrue(cfg["CONN_HEALTH_CHECKS"])
        self.assertNotIn("OPTIONS", cfg)

    def test_postgres_sxema_nomlari(self):
        for scheme in ("postgres", "postgresql", "PGSQL"):
            url = f"{scheme}://u:p@h/b"
            self.assertEqual(parse_database_url(url, BASE)["NAME"], "b")

    def test_parolda_maxsus_belgilar(self):
        cfg = parse_database_url("postgresql://u:p%40ss%2Fw%3Ard@h/b", BASE)
        self.assertEqual(cfg["PASSWORD"], "p@ss/w:rd")

    def test_ssl_va_timeout(self):
        cfg = parse_database_url("postgresql://u:p@h/b?sslmode=require&connect_timeout=5", BASE)
        self.assertEqual(cfg["OPTIONS"], {"sslmode": "require", "connect_timeout": 5})

    def test_notanish_parametr_rad_etiladi(self):
        with self.assertRaises(ValueError):
            parse_database_url("postgresql://u:p@h/b?options=-c%20x", BASE)

    def test_baza_nomi_majburiy(self):
        for url in ("postgresql://u:p@h", "postgresql://u:p@h/"):
            with self.assertRaises(ValueError):
                parse_database_url(url, BASE)

    def test_sqlite_nisbiy_va_mutlaq(self):
        cfg = parse_database_url("sqlite:///db.sqlite3", BASE)
        self.assertEqual(cfg["NAME"], BASE / "db.sqlite3")
        self.assertEqual(
            parse_database_url("sqlite:////var/lib/m.db", BASE)["NAME"], Path("/var/lib/m.db")
        )

    def test_notanish_sxema(self):
        with self.assertRaises(ValueError):
            parse_database_url("mysql://u:p@h/b", BASE)


if __name__ == "__main__":
    unittest.main()
