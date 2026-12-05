# ADR 0004 — Production: PostgreSQL, gunicorn, whitenoise

**Holat:** qabul qilingan · **Masalalar:** DB-05, BUG-12, OPS-06, OPS-07

- **Baza:** prod'da faqat PostgreSQL (`DATABASE_URL`); `prod.py` boshqa baza bilan ishga tushmaydi.
  Dev — SQLite. CI sinovlari PostgreSQL'da yuradi (qulflar va parallel to'lovlar haqiqiy bazada).
- **Statik:** `gunicorn` + `whitenoise` (`STATIC_ROOT`). `CompressedStaticFilesStorage` tanlandi,
  `…ManifestStaticFilesStorage` EMAS: lokal vendor CSS'larda yo'q fayllarga havolalar bor
  (fontawesome `.ttf`, bootstrap `.map`) va manifest `collectstatic` ni yiqitadi. Kesh-buzish (hash)
  yo'qoladi — ichki vosita uchun maqbul.
- **Xavfsizlik:** HTTPS redirect, secure cookie, HSTS; `ALLOWED_HOSTS` aniq, `SECRET_KEY` ≥ 50 belgi.
  `/healthz/` — faqat SSL-redirect'dan istisno.
- **Jurnal/monitoring:** konsol + aylanuvchi fayl (`logs/app.log`); `SENTRY_DSN` berilsa Sentry
  (`send_default_pii=False`: voyaga yetmaganlar ma'lumoti yuborilmaydi).
- **Zaxira:** `scripts/backup_postgres.sh` (kunlik `pg_dump -Fc`), `scripts/restore_postgres.sh`.
