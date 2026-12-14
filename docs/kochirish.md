# Eski ma'lumotni ko'chirish — yo'riqnoma

Skript: `scripts/migrate_legacy_data.py` (6-qism, A bo'limi). Eski `db.sqlite3` ni repoga **qo'shmang**.

## 0. Tayyorgarlik
```bash
python manage.py migrate                    # yangi, BO'SH baza
python manage.py createsuperuser            # to'lov/chiqimlar shu foydalanuvchiga yoziladi
```

## 1. Reja (hech narsa yozilmaydi)
```bash
python scripts/migrate_legacy_data.py /xavfsiz/joy/db.sqlite3
```
- `tmp/migration/hisobot.md` — solishtirish jadvali, o'qituvchilar balansi, ogohlantirishlar.
- Chiqish kodi `2` — noaniqlik bor; `tmp/migration/qarorlar.shablon.json` yoziladi.

## 2. Noaniqliklarni hal qilish
Shablondagi `null` larni to'ldiring va qayta ishga tushiring:
```bash
python scripts/migrate_legacy_data.py /xavfsiz/joy/db.sqlite3 --qarorlar qarorlar.json
```
| Kalit | Qiymat | Qachon kerak |
|---|---|---|
| `guruh_fan` | fan ID | guruh bir nechta fanga bog'langan yoki fan topilmadi |
| `guruh_oqituvchi` | o'qituvchi ID | to'lovlar teng bo'lingan / to'lov yo'q va ustoz aniq emas |
| `guruh_daraja` | `katta`/`orta`/`kichik` | daraja tanilmadi |
| `oqituvchi_foiz` | 0..100 | foiz oraliqdan tashqarida |
| `fan_nomi` | yangi nom | fan nomi takror yoki bo'sh |
| `tolov_davr` / `chiqim_davr` | `YYYY-MM` | oy nomi tanilmadi, yoki takroriy to'lovni boshqa oyga o'tkazish |
| `tolov_bekor` | to'lov ID'lari ro'yxati | takroriy to'lov (faqat buxgalter qarori bilan): bekor qilingan holda ko'chadi |

## 3. Yuklash
```bash
python scripts/migrate_legacy_data.py /xavfsiz/joy/db.sqlite3 --qarorlar qarorlar.json --apply
```
Avval eski bazaning zaxirasi `backups/legacy/` ga (SHA-256 bilan) olinadi, so'ng bitta tranzaksiyada
yuklanadi va eski bilan solishtiriladi. Mos kelmasa — hammasi bekor, baza bo'sh qoladi.
Eski ID'lar saqlanadi (o'quvchi, o'qituvchi, fan, guruh).

## Nima qanday ko'chadi
| Yangi | Manba |
|---|---|
| `Guruh.fan` | `appone_fan_guruh`; bo'lmasa to'lovlardagi yagona fan; aks holda qaror |
| `Guruh.oqituvchi` | to'lovlarda eng ko'p uchragan o'qituvchi; teng/yo'q bo'lsa — fanni o'qitadigan yagona ustoz (ogohlantirish), aks holda qaror |
| `Yozilish` | `apptwo_guruh_oquvchi`; to'lovi bor-u guruhda yo'q o'quvchiga `tugagan` yozilish (BIZ-07 oqibati) |
| `Tolov.davr` | eski `oy` matni + to'lov sanasi yili (Toshkent); sanadan 6 oydan uzoq bo'lsa ogohlantirish |
| Ledger | har to'lov → `hisoblangan` (hozirgi foiz, `PercentShare`), har chiqim → `tolangan` |
| Narx | `oylik_tulov` ko'chirilmaydi; guruh narxiga mos kelmaganlar hisobotda sanaladi (chegirmani qo'lda belgilang) |

## BIZ-04 — balans farqi
TZ dagi misol: eski balans 3 334 000, to'lov/chiqimlardan hisob 568 000, farq 2 766 000 so'm.
Skript har o'qituvchi uchun farqni hisobotda ko'rsatadi, lekin **tuzatishni o'zi yozmaydi**: yuklashdan
keyin balans = hisoblangan − to'langan (konservativ). Buxgalter qaysi raqam to'g'riligini aniqlagach:
```bash
python scripts/migrate_legacy_data.py db.sqlite3 --qarorlar qarorlar.json --apply \
  --tuzatish-tasdiqlangan --tuzatish-izoh "Buxgalter F.I.Sh., 2026-12-10"
```
yoki — eski `maosh` noto'g'ri deb topilsa — tuzatishsiz qoldiring va qarorni shu faylga yozib qo'ying:

| Sana | O'qituvchi | Eski `maosh` | Hisob | Farq | Qaror (kim) |
|---|---|---|---|---|---|
| | | | | | |

## Keyin
O'quvchilar soni, guruhlar, to'lovlar, chiqimlar va jami summalar hisobotdagi "Solishtirish" jadvalida
ko'rinadi (hujjatdagi 399 / 2 / 4 / 3 — faqat ma'lumot, haqiqiy tekshiruv eski baza bilan).

## 2026-12-14 holati (reja rejimi haqiqiy eski baza bilan ishga tushirildi)
- Manba: `Asosiy markaz/markaz/db.sqlite3` (SHA-256 `517222fb…9e994`), hisobot: `tmp/migration/hisobot.md`.
- Eski ↔ reja: o'quvchilar 399, fanlar 1, o'qituvchilar 1, to'lovlar 4 (960 000 so'm), chiqimlar 3 (200 000 so'm) — mos.
- **Qaror kutayotgan 2 noaniqlik:** guruh#7 «Matematika 1» (4 o'quvchili, to'lovsiz) uchun
  `guruh_fan` (eski bazada faqat «Dasturlash» fani bor — yangi bazada «Matematika» fanini yaratib, ID sini berish kerak
  yoki mavjud fanni tanlash) va `guruh_oqituvchi` (eski bazada bitta o'qituvchi: #1 Shukurullo Soyibov).
- BIZ-04: #1 eski `maosh` 3 334 000, hisob 568 000, farq 2 766 000 — buxgalter tasdig'i kerak.
- 188 ta o'quvchining eski telefoni `+998XXXXXXXXX` ko'rinishiga kelmadi (eski qiymat saqlanadi, keyin tahrirlanadi).
- `--apply` oqimi sinov bazasida tekshirildi (qarorlar: guruh#7 → fan 1, o'qituvchi 1): 399 o'quvchi, 2 guruh,
  4 to'lov, 3 chiqim, 10 yozilish, ledger yig'indisi 568 000 — barcha solishtiruvlar ✅.
  Haqiqiy bazaga yuklashdan avval loyihaning ishchi `db.sqlite3` faylini almashtirish/arxivlash kerak
  (hozirgi fayl qo'lda kiritilgan sinov ma'lumotlari bilan).
