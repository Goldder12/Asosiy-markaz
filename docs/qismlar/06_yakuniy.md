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
- [x] Umumiy qamrov ≥ 70 %, `billing` va `courses` services ≥ 90 %
- [x] `ruff` toza, `import *` yo'q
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
**2026-12-14 — lokal tekshiruv (Python 3.14, SQLite, `.venv`; PostgreSQL/CI muhiti emas):**
- [x] `pytest --cov` — **497 passed, 2 skipped** (parallel to'lov testlari SQLite'da o'tkazib yuboriladi), 95.97 % qamrov
- [x] Qamrov: umumiy **95.97 %** (≥ 70 %), `billing/services` + `courses/services.py` — **99 %** (≥ 90 %)
- [x] `ruff check .` va `ruff format --check .` — toza (butun loyiha bir marta formatlandi)
- [x] `python manage.py check --deploy --settings=config.settings.prod` — ogohlantirishsiz
- [x] `collectstatic --noinput` (prod sozlamalari, whitenoise) — 137 fayl yig'ildi
- [ ] `docker compose up` — `docker compose config` to'g'ri (sinov muhitida ishga tushirilmadi, ixtiyoriy)
- [ ] Haqiqiy `db.sqlite3` bilan `--apply`: reja rejimida 2 ta qaror kutayotgan noaniqlik bor (guruh#7 «Matematika 1» uchun fan va o'qituvchi), BIZ-04 balans farqi (2 766 000) buxgalter tasdig'ini kutadi. `--apply` oqimi **sinov bazasida** to'liq tekshirildi (399 o'quvchi, 2 guruh, 4 to'lov, 3 chiqim — barcha solishtiruvlar ✅). Batafsil: `docs/kochirish.md`.

**Tekshiruvda topilib tuzatilgan xatolar:**
- Kirish bloklanganda (429) `LoginForm.add_error` `cleaned_data` yo'qligidan 500 berardi → tuzatildi.
- `OquvchiForm`: yaroqsiz `ota_ona_telefon` jimgina `None` bo'lib qolardi → endi validatsiya xatosi.
- `OqituvchiForm`: `foiz="   "` (bo'sh joy) «Raqamni kiriting» xatosini berardi → endi 0.
- `PaymentService.accept`: poyga holatida bazaning UNIQUE cheklovi `IntegrityError` bo'lib chiqardi → `DuplicatePayment` ga aylantiriladi (ichki savepoint bilan).
- `billing` viewlari testlari: F.I.Sh. tartibi (`familiya ism` — `full_name` kabi) va HTML-escape qilingan apostrof bo'yicha kutilmalar tuzatildi.
- Legacy testida SQLite ulanishi Windows'da faylni bloklab qolardi → ulanish yopiladi.
- Ruff: uzun qatorlar, `Registry[T]` (PEP 695), B008 standart argument, import tartibi.

**Ataylab qoldirilgan:** `config/settings/{dev,prod}.py` da `from .base import *` (Django an'anasi; ruff `F403/F405`
faqat shu fayllar uchun o'chirilgan). Tavsiya etilgan imkoniyatlar (davomat, jadval, PDF chek, SMS) — keyingi bosqich.
