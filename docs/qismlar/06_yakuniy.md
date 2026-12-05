# 6-QISM — Frontend yakuni, eski ma'lumotni ko'chirish, testlar, joylashtirish

**Maqsad:** hamma narsani yagona ko'rinishga keltirish, eski bazadan ma'lumotni xavfsiz ko'chirish, ishga tushirish.
**Oldingi qism:** 1–5. **Taxminiy vaqt:** 4–5 kun.

## Nima quriladi
```
scripts/migrate_legacy_data.py     eski db.sqlite3 → yangi sxema + solishtirish hisoboti
static/css/app.css  static/js/app.js  static/vendor/ (faqat ishlatiladigan)
tests/e2e/                         to'lov → ulush → maosh to'lash to'liq oqimi
.github/workflows/ci.yml           ruff + pytest + check --deploy
Dockerfile, docker-compose.yml     (ixtiyoriy)    docs/adr/   arxitektura qarorlari
```

## Bartaraf etiladigan masalalar (TZ)
| ID | Mazmuni |
|---|---|
| DB-04 | Eski 15 migratsiya o'rniga toza boshlash; ma'lumot skript orqali |
| DB-05 | PostgreSQL (prod), zaxira nusxa va tiklash |
| FE-01…FE-06 | Qolgan sahifalarni `base.html` ga, `{% url %}`, inline JS → `app.js`, faol menyu, bir xil til |
| OPS-06, OPS-07 | CI, `LOGGING`, monitoring (Sentry yoki fayl jurnali) |
| BUG-12 | `gunicorn` + `whitenoise`, `STATIC_ROOT` |
| BIZ-04 | Balans farqini hujjatlashtirish |

## Vazifalar
### A. Ma'lumotni ko'chirish (`STRUKTURE.md` §8)
- [x] Eski `db.sqlite3` zaxira nusxasi (**repoga qo'shilmaydi**, shaxsiy ma'lumot bor)
- [x] `Guruh.fan`, `Guruh.oqituvchi`, `Yozilish`, `Tolov.davr` ni eski jadvallardan to'ldirish; noaniq holatlar uchun qo'lda hal qilish ro'yxati
- [x] Ledger: eski to'lovlar → `hisoblangan`, eski chiqimlar → `tolangan`, farq → bitta `tuzatish` (buxgalter tasdig'idan keyin)
- [x] Solishtirish hisoboti: o'quvchilar 399, guruhlar 2, to'lovlar 4, chiqimlar 3; jami summalar
### B. Frontend
- [x] Barcha sahifalar `base.html` dan; bitta Bootstrap; lokal `vendor/`
- [x] `404/500`, xabarlar, bir xil o'zbek tili
### C. Sifat
- [ ] Umumiy qamrov ≥ 70 %, `billing` va `courses` services ≥ 90 %
- [ ] `ruff` toza, `import *` yo'q
### D. Joylashtirish
- [x] `prod.py`: PostgreSQL, `whitenoise`, secure cookie, HSTS
- [x] Kunlik zaxira (`pg_dump`) va tiklash tartibi
- [x] CI; `check --deploy`
- [ ] (Tavsiya, keyinroq) davomat, dars jadvali, chek PDF, SMS/Telegram eslatma, kunlik kassa yopilishi

## Qabul mezoni (butun loyiha uchun)
1. `check --deploy` ogohlantirishsiz, kodda sir yo'q.
2. Barcha o'zgartiruvchi amallar POST + CSRF; rollar sinovdan o'tgan.
3. `oqituvchi.balans == SUM(ledger)`.
4. `UNIQUE(yozilish, davr)` ishlaydi.
5. Ko'chirilgan ma'lumot eski bilan mos, farq hujjatlashtirilgan.
6. Testlar yashil; bitta `base.html`; internetsiz ishlaydi.

## Bajarilganlar holati (6-qism yakunlanganda)
**Yozilgan va sinalgan (Django'siz):** ko'chirish skriptining toza qismi — 37 test, `tests/test_dburl.py` — 8 test.
**Yozilgan, lekin shu muhitda ISHGA TUSHIRILMAGAN** (Django/PostgreSQL/ruff o'rnatilmagan, tarmoq yopiq edi) —
o'z kompyuteringizda/CI'da birinchi navbatda yurgizing:
- [ ] `pytest` — jumladan `tests/e2e/`, `tests/legacy/test_apply_legacy_data.py`, `apps/core/tests/test_health.py`
- [ ] Qamrov: umumiy ≥ 70 %, `billing`/`courses` services ≥ 90 % (CI tekshiradi; o'lchanmagan)
- [ ] `ruff check . && ruff format .` (skript va yangi testlar qo'lda yozilgan — bir marta `ruff format .` kerak)
- [ ] `python manage.py check --deploy --settings=config.settings.prod` (ogohlantirishsiz)
- [ ] `collectstatic` va `docker compose up` (ixtiyoriy)
- [ ] Haqiqiy `db.sqlite3` bilan `scripts/migrate_legacy_data.py` (reja → qarorlar → `--apply`), `docs/kochirish.md`
**Ataylab qoldirilgan:** `config/settings/{dev,prod}.py` da `from .base import *` (Django an'anasi; ruff `F403/F405`
faqat shu fayllar uchun o'chirilgan). Tavsiya etilgan imkoniyatlar (davomat, jadval, PDF chek, SMS) — keyingi bosqich.
