# 2-QISM — O'quvchilar va o'qituvchilar

**Maqsad:** ikki mustaqil ma'lumotnoma: `students` va `teachers` (CRUD, qidiruv, arxivlash).
**Oldingi qism:** 1-qism (core, accounts, base.html). **Taxminiy vaqt:** 3–4 kun.

## Nima quriladi
```
apps/students/   models (Oquvchi), forms, repositories, services, views, urls, templates/students/, tests/
apps/teachers/   models (Oqituvchi), forms, repositories, services, views, urls, templates/teachers/, tests/
```
Modellar (`STRUKTURE.md` §3.2):
- `Oquvchi`: ism, familiya, manzil, maktab, telefon (normallashtirilgan), ota_onasi, ota_ona_telefon, **holat (faol/arxiv)**. `oylik_tulov` **yo'q**.
- `Oqituvchi`: ism, telefon, `foiz` (Decimal 5,2, CHECK 0–100), faol. **`maosh` maydoni yo'q** — balans 4-qismda ledger'dan hisoblanadi (hozircha xossa `balans` qoldiriladi, qiymati 4-qismda to'ldiriladi).

## Bartaraf etiladigan masalalar (TZ)
| ID | Mazmuni |
|---|---|
| BUG-03 | `foiz` bo'sh bo'lsa 500 xato |
| BUG-06 | Noto'g'ri nomlangan forma maydonlari (`familiya ← phone`, `maktab ← yoshi`), `OquvchiForm` ishlatilmaydi |
| BUG-09 | `Model.objects.get` → `get_object_or_404` |
| BUG-11 | `ChiqimView` xatoda kontekstsiz chizadi (bu qismda faqat o'qituvchi sahifasi; chiqim — 4-qism) |
| SEC-02 | O'chirish GET orqali → POST + CSRF; o'chirish o'rniga **arxivlash** |
| BIZ-03 | O'qituvchi tahrir formasidan `maosh` olib tashlanadi |
| BIZ-12 | `Oquvchi.oylik_tulov` olib tashlanadi |
| BIZ-13 | Arxivlash siyosati |
| DB-01, DB-06 | `CHECK foiz 0–100`, telefon validatori |
| FE-03, FE-04 | Ro'yxatda server tomonida qidiruv (ism, familiya, telefon) + paginatsiya |
| PERF-03 | Paginatsiya + `order_by` |

## Vazifalar
- [x] `Oquvchi`, `Oqituvchi` modellari + cheklovlar + migratsiya
- [x] `OquvchiForm`, `OqituvchiForm` (validatsiya shu yerda)
- [x] Repository + service (yaratish, tahrirlash, arxivlash)
- [x] CBV'lar: ro'yxat (qidiruv/paginatsiya), qo'shish, tahrir, arxivlash (POST)
- [x] Shablonlar `base.html` dan; `{% url 'students:list' %}` ko'rinishida
- [x] Testlar: CHECK foiz, telefon normallashtirish, arxivlash, ruxsatlar

## Eski koddan nima olinadi (`legacy/`)
- `appone/models.py` (`Oquvchi`, `Oqituvchi`), `appone/views.py` (`Oquvchilar*`, `Oqituvchi*`, `Yangi*`)
- `templates/oquvchilar_royxati.html`, `oquvchi_qoshish2.html`, `oquvchi_tahrir.html`, `oqituvchilar.html`, `oqituvchi_qoshish.html`, `oqituvchi_tahrir.html` — faqat tashqi ko'rinish uchun namuna

## Qabul mezoni
1. Qo'shish/tahrir/arxivlash ishlaydi; o'chirish faqat POST.
2. Qidiruv butun bazadan topadi (faqat ekrandagi qatorlardan emas).
3. `foiz` 0–100 dan tashqarida bazaning o'zi rad etadi.
