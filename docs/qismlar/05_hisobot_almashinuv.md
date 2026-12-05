# 5-QISM — Hisobotlar va Import/Export

**Maqsad:** statistika/diagrammalar (faqat o'qiydi) va Excel/CSV almashinuvi (xavfsiz, tranzaksiyali).
**Oldingi qism:** 4-qism (`Tolov`, ledger). **Taxminiy vaqt:** 4–5 kun.

## Nima quriladi
```
apps/reports/    selectors.py (RevenueSelector: guruh/oy/fan bo'yicha), views, urls, templates/reports/
apps/exchange/   interfaces.py (Exporter, Importer — Protocol), registry.py,
                 exporters/{base,xlsx,csv,datasets}.py, importers/{base,oquvchi,oqituvchi,guruh}.py,
                 views.py, urls.py
media/import_templates/   oquvchi_shablon.xlsx, oqituvchi_shablon.xlsx   (tayyor, ko'chirib qo'yilgan)
```
Kutubxona: faqat `openpyxl` + `csv` (pandas yo'q).

## Bartaraf etiladigan masalalar (TZ)
| ID | Mazmuni |
|---|---|
| BUG-04 | `export_guruh` va `import_guruh` ustun nomlari mos emas; xatolar `print` bilan yutiladi |
| BUG-05 | `redirect('/import/')`, `FILES['file']` yo'q bo'lsa 500, Excel `NaN` → `'nan'` |
| BUG-07 | Takroriy URL nomlari (`import`, `shablon_yuklab_olish`) |
| BUG-12 | `.xlsx` uchun noto'g'ri content-type |
| BUG-13 | Oylik diagramma xronologik emas; yillar mos emas |
| BIZ-03 | Excel import balansni yozmasligi kerak |
| SEC-08 | Hajm/tur/ustun tekshiruvi, formula-injection himoyasi (`=`, `+`, `-`, `@`) |
| ARC-02 | 5 ta alohida `export_*` + `if/elif` → registry (OCP) |
| ARC-05 | View'lar ORM/pandas'ga bog'lanmasin |
| PERF-02, PERF-03 | `select_related`, `bulk_create/bulk_update` |

## Vazifalar
- [x] `Exporter`/`Importer` interfeyslari, `registry` (yangi format = yangi klass)
- [x] `TabularExporter` (shablon usul), `XlsxExporter`, `CsvExporter`; datasetlar: oquvchi, tolov, guruh, statistika, bugun
- [x] Import: bitta tranzaksiya, **dry-run (oldindan ko'rish)**, qatorlar bo'yicha xato hisoboti
- [x] `RevenueSelector` va dashboard (oylik tushum, qarzdorlik, guruh to'liqligi); `data.json` diagramma uchun (bitta Chart.js, lokal)
- [x] Ruxsat: eksport va maosh hisobotlari faqat ruxsatli rollarga
- [x] Testlar: eksport → import aylanishi (round-trip); formula-injection; regressiya `StatTolovView` familiya filtri

## Eski koddan nima olinadi (`legacy/`)
- `apptwo/views.py`: `StatTolovView`, `tolov_chart_*`, `export_*`, `import_guruh`; `appone/views.py`: `ExportView`, `ImportView`, `import_oquvchi`
- `templates/stat_tolov.html`, `chart.html`, `import.html`, `import_oquvchi.html`, `import_guruh.html`

## Qabul mezoni
1. O'zi eksport qilgan fayl qayta import qilinadi.
2. Xato qatorlar foydalanuvchiga raqami va sababi bilan ko'rsatiladi; import yarim holda qolmaydi.
3. Yangi eksport turi qo'shish mavjud fayllarni o'zgartirishni talab qilmaydi.

---

## Bajarildi (5-qism)

**Manzillar:** `/hisobotlar/` (dashboard), `/hisobotlar/data.json`, `/almashinuv/` (indeks),
`/almashinuv/eksport/<nom>/?format=xlsx|csv`, `/almashinuv/import/<nom>/` (yuklash + oldindan ko'rish),
`/almashinuv/import/<nom>/tasdiq/` (POST), `/almashinuv/shablon/<nom>/`.

**Eksport turlari:** `oquvchi`, `oqituvchi`, `guruh`, `tolov`, `bugun`, `statistika`, `maosh`.
**Import turlari:** `oquvchi` (kalit: ism+familiya+telefon), `oqituvchi` (ism+telefon), `guruh` (nomi).
Eksport sarlavhalari va import ustunlari bitta manbadan (`exchange/columns.py`); shablonlar shundan yasaladi
(`python manage.py build_import_templates`). Eski shablonlardagi `oylik_tulov`/`maosh` ustunlari olib tashlandi.

**Rollar:** o'quvchi/guruh eksporti — admin, kassir; o'qituvchi eksporti — admin; to'lov, statistika, maosh
eksporti va dashboard — admin, kassir. Import: o'quvchi — admin, kassir; o'qituvchi va guruh — admin.
Kuzatuvchi hech narsa ola olmaydi. Hammasi `exchange/permissions.py` va `reports/permissions.py` da.

**Import tartibi:** fayl tekshiriladi (tur, hajm 5 MB, ≤ 5000 qator, ZIP hajmi, ustunlar, formula belgilari) →
oldindan ko'rish (dry-run, hech narsa yozilmaydi) → tasdiqlash (fayl qayta tekshiriladi, bitta tranzaksiya,
`bulk_create`/`bulk_update`). Bitta xato qator bo'lsa — hech narsa yozilmaydi; xatolar qator raqami bilan.
Maosh/balans ustunlari e'tiborga olinmaydi (BIZ-03). Guruh importi yozilishlarga tegmaydi (BIZ-07).

**Yangi eksport turi qo'shish:** `exchange/exporters/` ga yangi modul/klass + `@register_dataset("nom")`.
Boshqa fayl o'zgarmaydi (registry papkani o'zi skanerlaydi).

**Qaror/izohlar:**
- «Guruh to'liqligi» — `Guruh` da sig'im maydoni yo'q, shuning uchun to'lov to'liqligi (to'liq to'laganlar soni
  va kutilgan summaning yig'ilgan ulushi) ko'rsatiladi.
- Diagramma uchun Chart.js fayli `static/vendor/chartjs/chart.umd.min.js` ga qo'yilishi kerak
  (ko'rsatma: shu papkadagi README). Fayl bo'lmasa sahifa oddiy ustunlar bilan ishlaydi.
- `requirements/base.txt` ga `defusedxml` qo'shildi (begona XLSX dagi XML hujumlaridan himoya).
