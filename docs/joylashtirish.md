# Joylashtirish (production)

## Muhit (`.env`)
```
DJANGO_SETTINGS_MODULE=config.settings.prod
SECRET_KEY=<kamida 50 belgi>
ALLOWED_HOSTS=markaz.example.uz
CSRF_TRUSTED_ORIGINS=https://markaz.example.uz
DATABASE_URL=postgresql://markaz:PAROL@127.0.0.1:5432/markaz
BEHIND_PROXY=True            # nginx/Caddy TLS ni tugatsa
# ixtiyoriy: SENTRY_DSN=..., SENTRY_ENVIRONMENT=production
```
Parolda `@ / :` kabi belgilar URL-kodlanadi (`@` → `%40`).

## Qadamlar
```bash
pip install -r requirements/prod.txt        # Sentry kerak bo'lsa: requirements/monitoring.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
python manage.py check --deploy             # ogohlantirishsiz bo'lishi kerak
gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3
```
Docker varianti: `docker compose up -d --build` (`.env` da `POSTGRES_PASSWORD`; TLS uchun proxy kerak).
Sog'liq tekshiruvi: `GET /healthz/` → `{"status": "ok"}` (503 — baza javob bermayapti).

## Zaxira va tiklash (DB-05)
Kunlik zaxira (cron, `markaz` foydalanuvchisi):
```
15 2 * * * cd /srv/markaz && ./scripts/backup_postgres.sh >> logs/backup.log 2>&1
```
`backups/db/markaz-*.dump` (chmod 700, 30 kun saqlanadi, har dump `pg_restore --list` bilan tekshiriladi).
Zaxirani **boshqa mashinaga ham** nusxalang (rsync/rclone) — bitta serverdagi zaxira zaxira emas.

Tiklash tartibi:
1. Veb-ilovani to'xtating.
2. **Avval bo'sh bazada sinang**: `DATABASE_URL=postgresql://.../sinov ./scripts/restore_postgres.sh backups/db/markaz-XXXX.dump`
3. Haqiqiy bazaga: `./scripts/restore_postgres.sh backups/db/markaz-XXXX.dump` (tasdiq so'raydi).
4. `python manage.py check && python manage.py showmigrations`, so'ng ilovani ishga tushiring va
   o'qituvchi balanslarini bittasida tekshiring (balans = ledger yig'indisi).
Tiklash tartibini kamida chorakda bir marta sinab ko'ring.

## Jurnal
`logs/app.log` (5 MB × 5 fayl). Sentry yoqilgan bo'lsa — xatolar u yerga ham tushadi (shaxsiy ma'lumotsiz).
