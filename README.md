# Asosiy markaz (o'quv markazi boshqaruvi)

Django loyihasini noldan qayta qurish. **Hozirgi holat: 1-qism (poydevor), 2-qism (o'quvchilar, o'qituvchilar), 3-qism (kurslar), 4-qism (billing), 5-qism (hisobotlar, import/eksport) va 6-qism (ko'chirish, CI, joylashtirish) tayyor.**

```
asosiy_markaz/
├── manage.py  pyproject.toml  requirements.txt  .env.example  .gitignore
├── config/            settings/{base,dev,prod}.py, urls.py, wsgi.py, asgi.py
├── apps/
│   ├── core/          TimeStampedModel, Period, MoneyField, validatorlar, rollar, paginatsiya
│   ├── accounts/      Profile.role, login (next + urinish cheklovi), logout (POST)
│   ├── students/      Oquvchi: ro'yxat (qidiruv, paginatsiya), qo'shish, tahrir, arxivlash (POST)
│   ├── teachers/      Oqituvchi: xuddi shunday; foiz 0–100 (bazada CHECK)
│   ├── courses/       Fan, Guruh (fan + o'qituvchi majburiy), Yozilish (through: holat, chegirma)
│   ├── reports/       Dashboard: oylik tushum, fan/guruh bo'yicha, qarzdorlik, guruh to'liqligi (faqat o'qiydi)
│   └── exchange/      Excel/CSV eksport (registry) va import (dry-run, bitta tranzaksiya)
├── templates/         base.html, partials/, auth/login.html, errors/{403,404,500}.html
├── static/            css/app.css, js/app.js, vendor/ (Bootstrap, jQuery, ikonalar — lokal)
├── docs/              00_REJA.md, qismlar/, original/ (TZ, TD, STRUKTURE)
├── legacy/            eski kod (faqat ko'rib chiqish uchun, ishga tushirilmaydi)
├── scripts/           migrate_legacy_data.py, backup_postgres.sh, restore_postgres.sh
├── tests/             e2e/ (to'lov → ulush → maosh), legacy/ (ko'chirish sinovlari)
├── .github/workflows/ci.yml   Dockerfile  docker-compose.yml  (ixtiyoriy)
└── media/import_templates/   Excel shablonlari
```

## Ishga tushirish
```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env           # Linux/macOS: cp .env.example .env
```
`.env` ichidagi `SECRET_KEY` ni **yangisiga almashtiring** (kalitsiz loyiha ishga tushmaydi):
```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```
Keyin:
```bash
python manage.py migrate
python manage.py createsuperuser     # superuser avtomatik "admin" roli oladi
python manage.py runserver
```
Brauzerda `http://127.0.0.1:8000/` — kirish sahifasi.

## Rollar
`admin`, `kassir`, `kuzatuvchi` (Profile.role). Rol berish: `/admin/` → Foydalanuvchilar → foydalanuvchini oching → "Rol".
Roli yo'q foydalanuvchi tizimga kirsa ham himoyalangan sahifalarda **403** oladi.
View'larda: `class X(RolePermissionMixin, ...)`, `allowed_roles = ("admin", "kassir")`.

## Rollar bo'yicha ruxsat (o'quvchilar / o'qituvchilar)
| Amal | admin | kassir | kuzatuvchi |
|---|---|---|---|
| Ro'yxatni ko'rish | + | + | + |
| O'quvchini qo'shish/tahrirlash/arxivlash | + | + | — |
| O'qituvchini qo'shish/tahrirlash/arxivlash | + | — | — |

O'zgartirish: `apps/<app>/views.py` dagi `WRITE_ROLES`.

## Rollar bo'yicha ruxsat (kurslar)
| Amal | admin | kassir | kuzatuvchi |
|---|---|---|---|
| Guruh/fanlarni va guruh a'zolarini ko'rish | + | + | + |
| Fan, guruh qo'shish/tahrirlash/arxivlash | + | — | — |
| O'quvchini guruhga qo'shish, to'xtatish, davom ettirish, chiqarish | + | + | — |
| Chegirmani o'zgartirish | + | — | — |

O'zgartirish: `apps/courses/views.py` dagi `STRUCTURE_ROLES`, `ENROLL_ROLES`, `DISCOUNT_ROLES`.

Manzillar: `/guruhlar/`, `/guruhlar/<pk>/` (a'zolar), `/guruhlar/<pk>/oquvchilar/` (qo'shish uchun tanlash), `/fanlar/`.

## Hisobotlar va import/eksport (5-qism)
`/hisobotlar/` — dashboard (admin, kassir). `/almashinuv/` — eksport (XLSX/CSV) va import.
Import avval tekshiriladi va natija ko'rsatiladi, faqat tasdiqlangandan keyin saqlanadi; xato bo'lsa hech narsa
yozilmaydi. Excel shablonlari: `python manage.py build_import_templates`. Diagramma uchun lokal Chart.js:
`static/vendor/chartjs/README.md`. Batafsil: `docs/qismlar/05_hisobot_almashinuv.md`.

## Sifat
```bash
python manage.py test        # yoki: pytest
ruff check . && ruff format --check .
python manage.py check --deploy --settings=config.settings.prod
```

## Production
`docs/joylashtirish.md` — muhit, `check --deploy`, gunicorn + whitenoise, PostgreSQL (`DATABASE_URL`),
kunlik zaxira (`scripts/backup_postgres.sh`) va tiklash tartibi. Docker: `docker compose up -d --build`.
Arxitektura qarorlari: `docs/adr/`.

## Eski ma'lumotni ko'chirish
`docs/kochirish.md`: `python scripts/migrate_legacy_data.py db.sqlite3` (reja, hech narsa yozmaydi) →
noaniqliklarni `--qarorlar` bilan hal qilish → `--apply`. Balans farqi (BIZ-04) buxgalter tasdig'idan keyin tuzatiladi.

## Eslatma
Eski `db.sqlite3` (399 o'quvchining shaxsiy ma'lumoti) bu papkaga **kiritilmagan**. Uni o'zingizda xavfsiz saqlang; ko'chirish skripti uchun kerak (`docs/kochirish.md`).
