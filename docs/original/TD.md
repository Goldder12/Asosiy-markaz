# TD.md — Nimani o'zgartirish va nimani qo'shish kerak

> Manba: `TZ.md` (masalalar, ID'lar shu yerdan), maqsad: `STRUKTURE.md`.
> Har bir band oxirida qavs ichida bartaraf etadigan masala ID'lari ko'rsatilgan.
> Vaqt baholari taxminiy (bitta dasturchi, kun hisobida) — jamoa va talabga qarab aniqlashtiriladi.

---

## 0-bosqich. Birinchi navbatda (1–2 kun) — xavfsiz va tez tuzatishlar

### 0.1. Repo va sirlar
- [ ] `.gitignore` yaratish: `.venv/`, `.idea/`, `__pycache__/`, `*.pyc`, `*.sqlite3`, `.env`, `media/` *(OPS-01, OPS-02)*
- [ ] `db.sqlite3` ni repodan chiqarish; real ma'lumot faqat serverda; test uchun **anonimlashtirilgan** namunaviy baza (fixtures) *(SEC-05)*
- [ ] `templates.zip` ni o'chirish; `templates/shablonlar/*.xlsx` ni `media/import_templates/` ga ko'chirish *(OPS-04, FE-05)*
- [ ] `requirements.txt` yozish (Django, pandas yoki faqat openpyxl, openpyxl) va Python versiyasini tanlash (Django 5.1 ↔ Python ≤ 3.13) *(OPS-03, OPS-05)*
- [ ] `README.md` ni UTF-8 da qayta yozish; `main.py` ni o'chirish *(OPS-03)*
- [ ] **Git tarixini boshlash** (hozir commit yo'q) — birinchi commit tozalangan holda

### 0.2. Xavfsizlik
- [ ] `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` ni `.env` ga ko'chirish; **ochiq qolgan joriy kalitni almashtirish** *(SEC-01)*
- [ ] Barcha o'chirish amallarini **POST + CSRF** ga o'tkazish (`guruh_ochir`, `oqituvchi_ochir`, `oquvchi_delete` va ulardagi `window.location.href`) *(SEC-02)*
- [ ] **Logout** (POST) qo'shish va menyuga chiqish tugmasi; login'da `next` ni qo'llab-quvvatlash; `django-axes` yoki oddiy urinish cheklovi *(SEC-04, FE-06)*
- [ ] `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, HSTS (prod) *(SEC-06)*
- [ ] Admin parolini almashtirish (bazada bitta `admin` bor)

### 0.3. Aniq xatolar
- [ ] `redirect('guruh_list')` → `redirect('guruh')` *(BUG-01)*
- [ ] `oquvchi__fam__contains` → `oquvchi__familiya__icontains` *(BUG-02)*
- [ ] `OqituvchiQoshishView`: `foiz` bo'sh bo'lsa `0` *(BUG-03)*
- [ ] `export_guruh`/`import_guruh` ustun nomlarini birlashtirish; `print` o'rniga xato hisoboti (qaysi qator, nima uchun) *(BUG-04)*
- [ ] `redirect('/import/')` ni to'g'rilash; `request.FILES.get('file')`; Excel `NaN` → `''`/`None` *(BUG-05)*
- [ ] `Model.objects.get(...)` → `get_object_or_404` (8 joyda) *(BUG-09)*
- [ ] `GuruhOquvchiQoshish`: `limit` ni `try/except` ga, **va `set()` o'rniga faqat ko'rinayotganlarni boshqaradigan mantiq** (yoki ro'yxatni to'liq ko'rsatish). Hozirgi holat o'quvchilarni yo'qotadi *(BIZ-07)*
- [ ] `ChiqimView.post` xatoda to'liq kontekst bilan qayta chizsin *(BUG-11)*
- [ ] `import.html` / `import_oquvchi.html` dagi `/oquvchi_ochir/` JS'ini olib tashlash *(FE-03)*
- [ ] Takroriy URL nomlarini noyob qilish (`oqituvchilar-list` ×3, `import` ×2, `shablon_yuklab_olish` ×2) *(BUG-07)*
- [ ] O'lik kodni o'chirish: `OquvchView` (yo'q shablon), `TolovView` (noto'g'ri shablon), `GuruhOquvchiView` dagi ishlatilmagan hisob; `guruh2.html`, `oquvchilar_ochirish.html` ni tekshirib olib tashlash *(BUG-08)*
- [ ] `dan`/`gacha` filtrlarida oxirgi kunni qamrab olish (`sana__date__lte` yoki `gacha + 1 kun`) *(BUG-10)*
- [ ] Oylik diagramma tartibini xronologik qilish (`davr` bo'yicha); barcha diagrammalarda bir xil davr *(BUG-13)*
- [ ] `sana=now()` uzatilishini olib tashlash (`auto_now_add` bilan ziddiyat) *(BUG-14)*
- [ ] Chek sahifasiga ruxsat tekshiruvi (rol) va ketma-ket ID o'rniga `UUID`/imzolangan havola *(SEC-09)*
- [ ] Xalqaro `strftime('%B')` ni o'zbekcha oy nomi bilan almashtirish (vaqtincha — yagona `OY_NOMLARI`) *(BIZ-10)*

### 0.4. Moliyaviy "to'xtatish" choralari (kutilayotgan qayta ishlashgacha)
- [ ] `Tolov.save()` va `Chiqimlar.save()` dagi maosh o'zgarishini **faqat yaratishda** (`if self._state.adding`) bajaradigan qilish — tahrirda ikki marta hisoblanishini darhol to'xtatadi *(BIZ-01, BIZ-02)*
- [ ] Maosh o'zgarishini `F('maosh') + x` va `transaction.atomic` + `select_for_update()` bilan bajarish *(BIZ-02)*
- [ ] To'lov summasi `> 0`, o'qituvchi/fan/guruh/o'quvchi bog'liqligi serverda tekshiriladigan qilish *(BIZ-06)*
- [ ] O'qituvchi tahrir formasidan `maosh` maydonini olib tashlash *(BIZ-03)*
- [ ] Mavjud balans farqini (3 334 000 va hisoblangan 568 000) buxgalter bilan **qo'lda tekshirib** aniqlash — qaysi biri to'g'ri *(BIZ-04)*

---

## 1-bosqich. Ma'lumotlar modeli (3–5 kun)

`STRUKTURE.md` §3 dagi sxemaga o'tish.

### O'zgartirish
- [ ] `Guruh` ga `fan` (FK) va `oqituvchi` (FK) qo'shish; `Fan.guruh` M2M ni olib tashlash *(BIZ-05, BIZ-08)*
- [ ] `Guruh.oquvchi` M2M → `Yozilish` (`through`) modeli *(BIZ-13)*
- [ ] `Tolov`: `oquvchi/guruh/fan/oqituvchi` FK'lar o'rniga `yozilish` FK; `oy` (matn) → `davr` (DateField); `UNIQUE(yozilish, davr)` *(BIZ-05, BIZ-10, BIZ-11)*
- [ ] `Oqituvchi.maosh` → olib tashlash, balans = ledger yig'indisi; `foiz` → `Decimal(5,2)` + `CHECK 0–100` *(BIZ-03, DB-01)*
- [ ] `Oquvchi.oylik_tulov` → olib tashlash (narx — `Guruh.narx`, chegirma — `Yozilish.chegirma`) *(BIZ-12)*
- [ ] Pul maydonlarini yagona `MoneyField` ga keltirish *(BIZ-09, DB-03)*
- [ ] Telefonlarni normallashtirish + validator *(DB-06)*
- [ ] Indekslar: `Tolov.davr`, `Tolov.tolangan_vaqt`; `CHECK summa > 0` *(DB-01, DB-02)*
- [ ] Settings: `TIME_ZONE='Asia/Tashkent'`, `LANGUAGE_CODE='uz'`; hamma joyda `timezone.localdate()/now()` *(BIZ-14)*

### Qo'shish
- [ ] `MaoshOperatsiyasi` (ledger, o'zgarmas) va `Chiqim` (eski `Chiqimlar`) *(BIZ-01…04)*
- [ ] `TimeStampedModel` (`created_at`, `updated_at`) barcha modellarga *(DB-03)*
- [ ] `Oquvchi.holat` (faol/arxiv) — o'chirish o'rniga arxivlash *(BIZ-13)*
- [ ] `accounts.Profile.role`
- [ ] **Ma'lumotni ko'chirish skripti** (`scripts/migrate_legacy_data.py`) va solishtirish hisoboti — `STRUKTURE.md` §8 *(DB-04)*
- [ ] Eski migratsiyalarni squash qilish (yangi sxema bilan toza boshlash, ma'lumot skript orqali) *(DB-04)*

---

## 2-bosqich. SOLID bo'yicha qayta ishlash (5–8 kun)

Tartib: `core` → `students/teachers/courses` → `billing` → `reports` → `exchange`. Har bosqichda testlar yashil bo'lishi shart.

### 2.1. Struktura
- [ ] `appone`/`apptwo` → `apps/{core, accounts, students, teachers, courses, billing, reports, exchange}`; `markaz/` → `config/` *(ARC-06)*
- [ ] `INSTALLED_APPS` dan `"markaz"` ni olib tashlash; `appone ↔ apptwo` aylanma bog'liqlikni yo'qotish (yo'nalish: `billing → courses → students/teachers`) *(ARC-06)*
- [ ] `config/urls.py` faqat `include()`; har app'da `urls.py` va `app_name` *(ARC-02, BUG-07, ARC-09)*
- [ ] `settings/{base,dev,prod}.py` *(OPS, SEC-01)*

### 2.2. S — Single Responsibility
- [ ] View'lardan biznes mantiqni `services` ga olib chiqish; view = HTTP xolos *(ARC-01)*
- [ ] Kiruvchi ma'lumot uchun `forms.py` (har amal uchun `ModelForm`/`Form`); `request.POST.get(...)` bilan to'g'ridan-to'g'ri `create()` ni yo'qotish; `OquvchiForm` ni haqiqatan ishlatish *(ARC-08, BUG-06)*
- [ ] Model `save()` ichidagi yon ta'sirlarni olib tashlash *(ARC-01, ARC-03)*
- [ ] `apptwo/views.py` (651 qator) ni app'larga bo'lish *(ARC-01)*

### 2.3. O — Open/Closed
- [ ] `ShareCalculator` (`PercentShare`) strategiyasi *(BIZ-09)*
- [ ] `exchange` — `Exporter`/`Importer` interfeysi, `registry`, `TabularExporter`; `export_tolov/statistika/bugun/guruh/oquvchi` va `ExportView` shu orqali *(ARC-02, ARC-07)*
- [ ] `login_required` ni 41 ta alohida o'ramdan `LoginRequiredMixin`/middleware ga *(ARC-02)*

### 2.4. L — Liskov
- [ ] Barcha exporter/importer/repository bir xil kontraktga amal qilsin; `save()` idempotent *(ARC-03)*
- [ ] CBV ga yagona uslub (FBV lar — `loginn`, `tahrir_oqituvchi`, `oqituvchi_ochir`, … — CBV ga) *(ARC-03, ARC-09)*

### 2.5. I — Interface Segregation
- [ ] `import *` larni olib tashlash; qo'llanilmagan importlarni tozalash (`ruff --select F`) *(ARC-04)*
- [ ] Tor `Protocol`lar: `TolovReader/Writer`, `Exporter`, `Clock`, `ShareCalculator` *(ARC-04)*

### 2.6. D — Dependency Inversion
- [ ] Repository qatlami (ORM faqat shu yerda); service'lar repository'ni konstruktor orqali oladi; kompozitsiya ildizi (`container.py`) *(ARC-05)*
- [ ] `pandas` ni olib tashlab `openpyxl` + `csv` bilan almashtirish (exporter ichida yashiriladi) *(PERF-03)*

### 2.7. DRY va nomlash
- [ ] Yagona `Period`/`OY_NOMLARI` (5 ta nusxa o'rniga) *(ARC-07)*
- [ ] `limit/qidiruv/paginatsiya` — bitta mixin (`core.pagination`) *(ARC-07, PERF-03)*
- [ ] Nomlar: `loginn` → `LoginView`, `importt`, `Oquvchi_tahrir`, `oylik_tulov` va h.k. *(ARC-09)*

---

## 3-bosqich. Yangi imkoniyatlar (kamchiliklarni to'ldirish)

### 3.1. Majburiy (TZ dagi kamchiliklarni yopadi)
- [ ] **Rollar va ruxsatlar** (`admin`, `kassir`, `kuzatuvchi`): maosh, eksport, tahrir — faqat ruxsatli rollar *(SEC-03)*
- [ ] **Audit jurnali** (`django-simple-history` yoki o'z modeli): to'lov, maosh, o'quvchi o'zgarishlari *(SEC-07)*
- [ ] **To'lovni bekor qilish (storno)** — o'chirish/tahrirlash o'rniga; sababi bilan *(BIZ-01)*
- [ ] **Qarzdorlik hisoboti**: `Yozilish` × oylar − to'lovlar; chegirma hisobga olinadi *(BIZ-10, BIZ-12)*
- [ ] **Maosh hisobi sahifasi**: hisoblangan / to'langan / qoldiq (ledger'dan), oy bo'yicha *(BIZ-03)*
- [ ] **Import**: bitta tranzaksiya, oldindan ko'rish (dry-run), qatorlar bo'yicha xato hisoboti, hajm/tur tekshiruvi, formula-injection himoyasi *(SEC-08, BUG-04, BUG-05)*
- [ ] **Xabar va xato sahifalari**: 404/500, foydalanuvchiga ichki xatoni ko'rsatmaslik; `LOGGING` *(ARC-08, OPS-07)*
- [ ] **Zaxira nusxa** (kunlik `sqlite`/`pg_dump`) va tiklash tartibi *(DB-05, OPS-06)*

### 3.2. Tavsiya etiladi (biznes qiymati yuqori)
- [ ] Davomat (darslarga qatnashish) va dars jadvali (guruh, kunlar, vaqt, xona)
- [ ] To'lov cheki PDF; to'lovni SMS/Telegram orqali tasdiqlash
- [ ] Qarzdorlarga SMS/Telegram eslatma
- [ ] Ota-ona kabineti yoki o'quvchi holati ko'rinishi (faqat o'qish)
- [ ] Kassa kunlik yopilishi (kunlik tushum solishtirmasi)
- [ ] Dashboard: oylik tushum, qarzdorlik, guruh to'liqligi, o'qituvchi yuklamasi
- [ ] Qidiruv: telefon, ism, familiya bo'yicha server tomonida (hozir faqat ism, yoki faqat ekrandagi qatorlar) *(FE-04)*

---

## 4-bosqich. Frontend (3–4 kun)

- [ ] Yagona `base.html`; barcha 14 ta mustaqil sahifani unga o'tkazish *(FE-01)*
- [ ] **Bitta** Bootstrap versiyasi (masalan 5.3.x) va bitta jQuery yoki jQuery'siz; fayllarni lokal `static/vendor/` ga olish (offline ishlash) *(FE-02)*
- [ ] `static/` dan ishlatilmaydigan AdminLTE/plaginlar/`.map` fayllarni olib tashlash (102 MB → bir necha MB) *(FE-02)*
- [ ] `href="/..."` → `{% url 'ns:name' %}` (≈ 50 joy) *(FE-05)*
- [ ] Qayta ishlatiladigan partial'lar: navbar, xabarlar, paginatsiya, o'chirishni tasdiqlash modali (POST forma) *(FE-03, SEC-02)*
- [ ] Mijoz tomonidagi qidiruv o'rniga server tomonidagi qidiruv + paginatsiya *(FE-04)*
- [ ] `import.html`/`import_oquvchi.html` ni ro'yxat nusxasidan alohida, sodda yuklash sahifalariga aylantirish *(FE-03)*
- [ ] Inline JS → `static/js/app.js`; faol menyu; `LANGUAGE_CODE='uz'` va matnlarni bir xil tilga keltirish *(FE-05, FE-06)*

---

## 5-bosqich. Sifat, unumdorlik, joylashtirish (3–4 kun)

### Testlar (minimal majburiy to'plam)
- [ ] To'lov qabul qilish: oddiy holat; takroriy to'lov rad etiladi; manfiy/0 summa rad etiladi; boshqa guruh o'quvchisi rad etiladi *(BIZ-06, BIZ-11)*
- [ ] To'lovni bekor qilish balansni to'g'ri tiklaydi; tahrir balansni ikki marta hisoblamaydi *(BIZ-01)*
- [ ] Ledger yig'indisi = balans; maosh to'lash balansdan oshsa rad etiladi; parallel to'lovlar (transaction test) *(BIZ-02)*
- [ ] `CHECK/UNIQUE` cheklovlar ishlaydi *(DB-01)*
- [ ] Eksport → import aylanishi (round-trip) *(BUG-04)*
- [ ] Ruxsat testlari: rolsiz foydalanuvchi maoshni ko'rmaydi/eksport qila olmaydi *(SEC-03)*
- [ ] Regressiya: `StatTolovView` familiya filtri, `import_guruh` redirect *(BUG-01, BUG-02)*
- [ ] Maqsad: `billing` va `courses` services ≥ 90 %, umumiy ≥ 70 %

### Unumdorlik
- [ ] `select_related/prefetch_related` (`export_tolov`, ro'yxatlar); `{% if i in guruh.oquvchi.all %}` o'rniga view'da `set` yuborish *(PERF-01, PERF-02)*
- [ ] Paginatsiya (`Paginator` + tartib `order_by`) *(PERF-03)*
- [ ] Import: `bulk_create/bulk_update` *(PERF-03)*

### Joylashtirish
- [ ] PostgreSQL (prod); `gunicorn` + `whitenoise` yoki nginx; `STATIC_ROOT` *(DB-05, BUG-12)*
- [ ] CI (GitHub Actions): `ruff`, `pytest`, `python manage.py check --deploy` *(OPS-06)*
- [ ] `Dockerfile` / `docker-compose.yml` (ixtiyoriy)
- [ ] Xatolar monitoringi (Sentry yoki fayl jurnali) *(OPS-07)*
- [ ] `docs/adr/` — asosiy qarorlar (ledger, `Period`, rollar)

---

## 6. Qabul mezonlari (tayyor deb hisoblash uchun)

1. `python manage.py check --deploy` — ogohlantirishsiz; kodda sirlar yo'q.
2. Barcha o'zgartiruvchi amallar POST + CSRF; logout ishlaydi; rollar sinovdan o'tgan.
3. Har qanday to'lov/maosh o'zgarishidan keyin `oqituvchi.balans == SUM(ledger)`; hisoblangan/to'langan hisobot buxgalteriya bilan mos.
4. `UNIQUE (yozilish, davr)` — takroriy to'lov bazaning o'zida imkonsiz.
5. Ko'chirilgan eski ma'lumot: o'quvchilar soni (399), guruhlar (2), to'lovlar (4), chiqimlar (3) mos; summalar solishtirilgan; balans farqi hujjatlashtirilgan.
6. View'larda ORM va `pandas/openpyxl` to'g'ridan-to'g'ri chaqirilmaydi; `import *` yo'q; `ruff` toza.
7. Testlar yashil, kritik service'lar ≥ 90 % qamrovda.
8. Bitta `base.html`, bitta Bootstrap versiyasi, internetsiz ishlaydi.

---

## 7. Umumiy baho va ustuvorlik

| Bosqich | Mazmun | Taxminiy hajm |
|---|---|---|
| 0 | Tez tuzatishlar, xavfsizlik | 1–2 kun |
| 1 | Ma'lumotlar modeli + ko'chirish | 3–5 kun |
| 2 | SOLID qayta ishlash | 5–8 kun |
| 3 | Yangi imkoniyatlar (majburiy qism) | 4–6 kun |
| 4 | Frontend | 3–4 kun |
| 5 | Testlar, unumdorlik, joylashtirish | 3–4 kun |
| **Jami** | | **≈ 19–29 kun** |

**Tavsiya:** 0-bosqichni zudlik bilan bajaring, so'ng 1 → 2 ni birga olib boring (model va servislar bir-biriga bog'liq). 3.2 dagi imkoniyatlar — talabga qarab keyinroq.
