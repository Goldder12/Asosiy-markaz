# TZ.md — "Asosiy markaz" loyihasi: xatoliklar va kamchiliklar hisoboti

> Sana: 2026-12-01
> Tekshirilgan arxivlar: `markaz.zip` (Django loyiha, 2 604 fayl) va `qo'shimch.zip` (PyCharm shell, 284 fayl)
> Tegishli hujjatlar: `TD.md` (nimani o'zgartirish/qo'shish), `STRUKTURE.md` (maqsadli struktura, jadvallar, SOLID)

---

## 1. Qisqacha xulosa

"Asosiy markaz" — o'quv markazi uchun Django 5.1 loyihasi: o'quvchilar, o'qituvchilar, fanlar, guruhlar, to'lovlar, o'qituvchi maoshi/chiqimlari, statistika va Excel/CSV import-export.

**Umumiy baho:** loyiha ishlaydigan prototip, lekin ishlab chiqarishga (real pul va real o'quvchilar ma'lumoti bilan) tayyor emas.

| Yo'nalish | Holat |
|---|---|
| Moliyaviy mantiq (to'lov → o'qituvchi maoshi) | **Kritik muammolar** — balans tahrirda ikki marta hisoblanadi, bazadagi real qoldiq hisobga mos kelmaydi |
| Xavfsizlik | **Jiddiy** — SECRET_KEY ochiq, o'chirish GET orqali, rollar yo'q, logout yo'q, bazada shaxsiy ma'lumotlar |
| Kod sifati | 6 ta aniq xato (500 beruvchi yo'llar), dublikat kod, `except Exception` bilan yutilgan xatolar |
| Arxitektura / SOLID | Barcha 5 prinsip buzilgan; biznes mantiq view ichida |
| Ma'lumotlar modeli | Noto'g'ri bog'lanishlar (o'qituvchi guruhga bog'lanmagan), oy matn sifatida, cheklovlar yo'q |
| Frontend | 5 xil Bootstrap versiyasi, 14 ta sahifa `base.html` dan foydalanmaydi, CDN'ga bog'liq |
| Testlar | Yo'q (barcha `tests.py` bo'sh) |

Jami: **8 yo'nalish bo'yicha 68 ta aniqlangan masala** (Kritik: 7, Yuqori: 21, O'rta: 31, Past: 9).

---

## 2. Tekshiruv usuli va cheklovlar

- Barcha Python fayllari (`models`, `views`, `urls`, `settings`, `admin`, `forms`) to'liq o'qildi; 34 ta shablon, URL va forma maydonlari solishtirildi.
- `db.sqlite3` sxemasi va ma'lumotlari SQL so'rovlar bilan tekshirildi (shaxsiy ma'lumotlar bu hisobotga ko'chirilmadi, faqat sonlar keltirildi).
- Barcha `.py` fayllar `py_compile` dan o'tdi (sintaksis xatosi yo'q).
- **Cheklov:** tekshiruv muhitida Django o'rnatilmagan va tarmoq yopiq edi, shuning uchun loyiha **ishga tushirilmadi** va testlar yurgizilmadi. Quyidagi xatolar kodni o'qish orqali aniqlangan. Har bir bandda fayl va qator ko'rsatilgan — ishga tushirib tasdiqlash tavsiya etiladi.

---

## 3. Ikki arxivni birlashtirish natijasi

| Arxiv | Nima ichida | Qiymati |
|---|---|---|
| `markaz.zip` | To'liq Django loyiha: `appone`, `apptwo`, `markaz` (config), `templates`, `static`, `db.sqlite3`, `templates.zip` | **Asosiy kod shu yerda** |
| `qo'shimch.zip` | PyCharm loyiha qobig'i "Asosiy markaz": `.idea`, bo'sh `.git` (bitta ham commit yo'q), Windows `.venv` (faqat pip, 404 `.py` fayl — hammasi pip'ning o'zi), `main.py` (PyCharm namunasi), `README.md` ("O-quv-markaz", UTF-16) | **Loyiha kodi yo'q** |

Xulosa: `qo'shimch.zip` da biznes kod mavjud emas — u `markaz.zip` joylashishi kerak bo'lgan PyCharm loyiha ildizi (`D:\pythonProject\Asosiy markaz`). Birlashtirilgan loyiha `asosiy_markaz/` papkasida: Django kodi + hujjatlar; `.venv`, `.idea`, `main.py` va bo'sh `.git` kiritilmadi (sabablari OPS-02 da).

---

## 4. Topilgan masalalar

Daraja: **Kritik** (pul/ma'lumot yo'qotadi yoki xavfsizlikka bevosita xavf) · **Yuqori** (xato yoki jiddiy xavf) · **O'rta** · **Past**.

### 4.1. Moliyaviy va biznes mantiq (BIZ)

| ID | Daraja | Joyi | Muammo | Oqibat |
|---|---|---|---|---|
| BIZ-01 | **Kritik** | `apptwo/models.py:26-30`, `apptwo/views.py:442` | `Tolov.save()` har safar saqlanganda o'qituvchi maoshiga ulushni **qayta qo'shadi**. To'lovni tahrirlash (`TolovEditView`) ham `save()` chaqiradi. Summa yoki o'qituvchi o'zgarganda eski ulush qaytarilmaydi; to'lov o'chirilganda ham balans tuzatilmaydi | Maosh balansi tahrir qilingan sari buziladi |
| BIZ-02 | **Kritik** | `appone/models.py:45-51` | `Chiqimlar.save()` har safar saqlanganda maoshdan **qayta ayiradi** (admin'da tahrir ham). `select_for_update`/`F()` yo'q — ikki parallel so'rov bir balansni ikki marta o'qiydi | Balans noto'g'ri, "lost update" |
| BIZ-03 | **Kritik** | `appone/models.py:28`, `appone/views.py:277`, `ImportView` | Maosh (`maosh`) — oddiy o'zgartiriladigan maydon, jurnal (ledger) yo'q. O'qituvchini tahrirlash formasi va Excel import balansni qo'lda yozishga ruxsat beradi | Hisob tarixi yo'q, audit imkonsiz |
| BIZ-04 | **Kritik** | `db.sqlite3` | **Real ma'lumotda tasdiqlandi:** yagona o'qituvchi balansi **3 334 000**, to'lov yozuvlaridan hisoblanganda esa 4 ta to'lovdan ulush 768 000 − 200 000 chiqim = **568 000** (boshlang'ich 0 bo'lsa). Farq 2 766 000 so'm | Balans yozuvlarga mos emas (BIZ-01/02/03 natijasi bo'lishi mumkin) |
| BIZ-05 | **Kritik** | `apptwo/models.py:8,17-19`, `appone/models.py:19-30` | O'qituvchi **guruhga bog'lanmagan** (migratsiya 0005 `guruh.oqituvchi` ni o'chirgan). O'qituvchi — Fan (M2M) — Guruh (M2M) zanjiri orqali taxmin qilinadi. Bir fanni ikki o'qituvchi o'qitsa, qaysi biri o'qitishi noma'lum. `Tolov` da `fan`, `guruh`, `oqituvchi` ajratilgan 3 ta FK — ular bir-biriga mos kelishi hech qayerda tekshirilmaydi | Noto'g'ri o'qituvchiga pul yoziladi |
| BIZ-06 | **Kritik** | `apptwo/views.py:279-307` | To'lov qabulida serverda tekshiruv yo'q: tanlangan guruhda o'quvchi borligi, fan guruhga tegishliligi, o'qituvchi fanni o'qitishi, `summa > 0` va guruh narxiga mosligi. Manfiy yoki 0 summa kiritilsa o'qituvchi balansi kamayadi | Noto'g'ri/soxta to'lov |
| BIZ-07 | Yuqori | `apptwo/views.py:146,159` | Guruhga o'quvchi qo'shishda ro'yxat `limit=20` bilan ko'rsatiladi, lekin `guruh.oquvchi.set(oquvchilar)` yuborilgan belgilar bilan **to'liq almashtiradi**. Ko'rinmagan o'quvchilar guruhdan **jimgina o'chib ketadi**. Shuningdek `int(limit)` xato qiymatda 500 beradi | O'quvchi-guruh bog'lanishlari yo'qoladi |
| BIZ-08 | Yuqori | `appone/models.py:20`, `appone/views.py:145` | "Bir guruh — bir fan" qoidasi faqat view'da tekshiriladi, model `Fan.guruh` ni M2M qilib qo'ygan; admin yoki import orqali buziladi | Ma'lumot yaxlitligi yo'q |
| BIZ-09 | Yuqori | `apptwo/models.py:28` | `Decimal * float` (`summa * foiz/100`): admin orqali yoki forma bilan `Decimal` summa kelsa `TypeError`. Hozir view `int(summa)` beradi, shuning uchun yashirin. `int()` kesish kasr qismini yo'qotadi. Pul turlari turlicha: `Decimal(10,2)`, `Decimal(10,0)`, `PositiveIntegerField`, `FloatField` | Admin'da to'lov qo'shib bo'lmaydi; yaxlitlash xatolari |
| BIZ-10 | Yuqori | `apptwo/views.py:320-324`, `appone/models.py:39-43`, `appone/views.py:203-205` | Oy matn sifatida saqlanadi. Bazada o'zbekcha ("May", "Iyun"), lekin `TolovRoyxatiView` inglizcha `strftime('%B')` ("December") bilan `oy__iexact` qidiradi — "to'lov qilgan" belgisi "May" dan boshqa oylarda **hech qachon mos kelmaydi**. `Chiqimlar` ro'yxatida `'Decabr'`, view'da `'Dekabr'`. Sana (yil) oy bilan bog'lanmagan | Qarzdorlik noto'g'ri ko'rinadi |
| BIZ-11 | Yuqori | `apptwo/views.py:288-297` | Takroriy to'lov tekshiruvi atomik emas, bazada `UNIQUE` cheklov yo'q. Qo'sh bosish — ikki to'lov | Dublikat to'lov |
| BIZ-12 | O'rta | `appone/models.py:13`, `apptwo/models.py:7` | Narx ikki joyda: `Oquvchi.oylik_tulov` va `Guruh.narx`. Bazada 399 o'quvchidan 107 tasining `oylik_tulov` qiymati hech bir guruh narxiga mos emas. Qarz, chegirma, qisman to'lov tushunchalari yo'q. Statistikadagi "kutilgan summa" (`Sum(guruh__narx)`) — to'lov soniga ko'paytirilgan narx, haqiqiy kutilgan tushum emas | Hisobotlar yolg'on bo'lishi mumkin |
| BIZ-13 | O'rta | `apptwo/models.py:8` | Guruh–o'quvchi aloqasi `through` modelsiz: qo'shilgan sana, holat (faol/chiqib ketgan), chegirma saqlanmaydi. O'quvchini arxivlash/o'chirish siyosati yo'q (`RESTRICT`) | Tarixiy hisob yuritib bo'lmaydi |
| BIZ-14 | O'rta | `settings.py:110-112`, `views` | `TIME_ZONE='UTC'`, `datetime.now()` (naive) va `timezone.now().date()` aralash. Toshkent (UTC+5) uchun "bugun" chegarasi 5 soatga siljiydi (`sana__date=bugun`) | "Bugungi to'lovlar" noto'g'ri |

### 4.2. Xavfsizlik (SEC)

| ID | Daraja | Joyi | Muammo |
|---|---|---|---|
| SEC-01 | **Kritik** | `markaz/settings.py:23,26,28` | `SECRET_KEY` kodda ochiq (`django-insecure-…`); `DEBUG`, `ALLOWED_HOSTS=['*']` kodga qattiq yozilgan; muhit o'zgaruvchilari yo'q |
| SEC-02 | Yuqori | `urls.py:14,18,44,50`; `oquvchilar_royxati.html:325`, `oqituvchilar.html:323` | O'quvchi, o'qituvchi, guruhni o'chirish **GET** orqali (`window.location.href`, `<a href>`): CSRF himoyasi ishlamaydi — begona sahifadagi `<img src="/guruh_ochir/6">` ma'lumot o'chiradi |
| SEC-03 | Yuqori | `urls.py` (hammasi `login_required`) | Rollar/ruxsatlar yo'q: har qanday tizimga kirgan foydalanuvchi maoshlarni ko'radi, o'quvchilar ro'yxatini (telefon, manzil) eksport qiladi, balansni tahrirlaydi. Tizimda faqat bitta `admin` superuser |
| SEC-04 | Yuqori | `appone/views.py:246-257`, shablonlar | **Logout yo'q** (na URL, na havola). Login: `next` e'tiborga olinmaydi, urinishlar cheklanmagan, xabar inglizcha |
| SEC-05 | Yuqori | `db.sqlite3` arxivda | Bazada **399 o'quvchining shaxsiy ma'lumoti** (ism, familiya, manzil, telefon, ota-ona telefoni — ko'pchiligi voyaga yetmagan) va admin parol xeshi; repoga tushish xavfi |
| SEC-06 | O'rta | `settings.py` | `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_*` (HSTS, SSL redirect), `X_FRAME_OPTIONS` sozlanmagan |
| SEC-07 | O'rta | barcha o'zgartiruvchi view'lar | Audit jurnali yo'q: kim, qachon, qaysi to'lov/maoshni o'zgartirgani saqlanmaydi (`django_admin_log` da faqat 8 yozuv) |
| SEC-08 | O'rta | `appone/views.py:97,415`, `apptwo/views.py:606`; `export_tolov` | Excel yuklashda hajm/tur/ustun tekshiruvi yo'q (`pd.read_excel` ixtiyoriy faylga); CSV/Excel eksportda `=`, `+`, `@` bilan boshlanuvchi matnlar uchun formula-injection himoyasi yo'q |
| SEC-09 | Past | `apptwo/views.py:644-649` | Chek (`/chek/<id>/`) ketma-ket ID bilan ochiladi; kirgan har kim istalgan to'lov chekini ko'radi |

### 4.3. Aniq xatolar (BUG)

| ID | Daraja | Joyi | Muammo |
|---|---|---|---|
| BUG-01 | Yuqori | `apptwo/views.py:640` | `redirect('guruh_list')` — bunday URL nomi yo'q → import muvaffaqiyatli tugagach `NoReverseMatch` (500). To'g'ri nom: `guruh` |
| BUG-02 | Yuqori | `apptwo/views.py:378` | `oquvchi__fam__contains` — `Oquvchi` da `fam` maydoni yo'q (`familiya`) → bugungi to'lovlarni familiya bo'yicha filtrlaganda `FieldError` |
| BUG-03 | Yuqori | `appone/views.py:63` | Forma bo'sh `foiz` yuborsa `foiz=None` → `FloatField(default=0)` NOT NULL → `IntegrityError` (500) |
| BUG-04 | Yuqori | `apptwo/views.py:583-589` vs `612-616` | `export_guruh` ustunlari kichik harfda (`nomi`, `daraja`…), `import_guruh` esa bosh harfli (`Nomi`, `Daraja`…) kutadi → o'zi eksport qilgan faylni import qila olmaydi; xatolar `print` bilan yutiladi (`:637`) |
| BUG-05 | Yuqori | `appone/views.py:68-69,415,423-428` | `redirect('/import/')` mavjud bo'lmagan URL (404); `request.FILES['file']` fayl yo'q bo'lsa `MultiValueDictKeyError`; `row.get('manzil','')` — Excel'da bo'sh katak `NaN` bo'lib, bazaga `'nan'` matni yoziladi |
| BUG-06 | Yuqori | `appone/views.py:368-374,393-399`; `oquvchi_qoshish2.html:139-151` | Forma maydonlari noto'g'ri nomlangan: `familiya ← POST['phone']`, `maktab ← POST['yoshi']` (yosh), `ota_onasi ← POST['uy']`. Ishlaydi, lekin chalkash va xatoga moyil; `OquvchiForm` (`forms.py`) hech qayerda ishlatilmaydi, `.update()` validatsiyani aylanib o'tadi |
| BUG-07 | O'rta | `urls.py:32,43,44` / `34,37` / `35,36` | URL nomlari takrorlangan: `oqituvchilar-list` (3 marta), `import` (2), `shablon_yuklab_olish` (2) → `{% url %}` noaniq. Natijada `import.html` va `import_oquvchi.html` shablon havolasi bir xil nomga qaraydi — bitta sahifada noto'g'ri shablon (o'qituvchi/o'quvchi) yuklanishi mumkin |
| BUG-08 | O'rta | `apptwo/views.py:195-236,114-134` | `TolovView` (`/tolov/`) `guruh.html` ni noto'g'ri kontekst bilan chiqaradi; `OquvchView` mavjud bo'lmagan `tolov_pilish.html` ni chaqiradi (yo'nalishsiz, o'lik kod); `GuruhOquvchiView` hisoblagan `oquvchi_tolov_yili` kontekstga berilmaydi |
| BUG-09 | O'rta | `apptwo/views.py:121,419,645`; `appone/views.py:161,208,306,384` | `Model.objects.get()` — mavjud bo'lmagan ID uchun 500 (`get_object_or_404` o'rniga) |
| BUG-10 | O'rta | `apptwo/views.py:390-392` | `dan`/`gacha` sana filtrlari: `sana__lte='2025-06-05'` shu kun 00:00 gacha — oxirgi kun to'lovlari tushib qoladi |
| BUG-11 | O'rta | `appone/views.py:233-234` | `ChiqimView.post` xatoda shablonni `chiqimlar`, `oylar`, `jami_summa` kontekstisiz chiqaradi — sahifa bo'sh ko'rinadi |
| BUG-12 | O'rta | `appone/views.py:84`; `settings.py:26`; `urls.py:8` | `.xlsx` ga `application/vnd.ms-excel` turi beriladi (Excel ogohlantiradi); `DEBUG=False` da `runserver` statik fayllarni bermaydi (`STATIC_ROOT`/whitenoise yo'q); `handler404` import qilinib qayta e'lon qilingan |
| BUG-13 | Past | `apptwo/views.py:538-570` | Oylik diagramma `order_by('oy')` — alifbo tartibida (Aprel, Avgust, …), xronologik emas; boshqa diagrammalar barcha yillarni, oylik faqat joriy yilni oladi |
| BUG-14 | Past | `models.py` ×2; `views.py:240,306` | `sana = auto_now_add=True` bo'lgani uchun view'dagi `sana=now()` e'tiborga olinmaydi (chalkash kod) |

### 4.4. Arxitektura va SOLID (ARC)

| ID | Daraja | Prinsip | Aniq misol |
|---|---|---|---|
| ARC-01 | Yuqori | **S** — Single Responsibility | `OquvchiToLovQabulView.post` (`apptwo/views.py:271-310`) bir vaqtda: HTTP parsing, validatsiya, dublikat tekshiruvi, to'lov yaratish, maosh hisoblash, xabar, redirect. `apptwo/views.py` — 651 qator: guruh, to'lov, statistika, diagramma, CSV, Excel, import — hammasi bitta faylda. Modellar `save()` ichida boshqa model balansini o'zgartiradi |
| ARC-02 | Yuqori | **O** — Open/Closed | Yangi eksport/import turi uchun mavjud kodni o'zgartirish kerak: `ExportView` `if/elif model_type`; `export_tolov`, `export_statistika`, `export_bugun`, `export_guruh`, `export_oquvchi` — 5 ta alohida, qisman takrorlanuvchi funksiya. `login_required(...)` 41 marta qo'lda o'ralgan |
| ARC-03 | O'rta | **L** — Liskov Substitution | `save()` metodlari bazaviy kontraktni buzadi (har chaqiriqda yon ta'sir — idempotent emas); CBV va FBV aralash, bir xil turdagi "o'chirish/tahrirlash" amallari turli imzo va xatti-harakatga ega |
| ARC-04 | O'rta | **I** — Interface Segregation | `from appone.models import *`, `from apptwo.views import *` (`urls.py:5-6`); qo'llanilmagan importlar (`pyexpat.errors.messages`, `Q`, `ProtectedError` va h.k.); abstraksiyalar/interfeyslar umuman yo'q |
| ARC-05 | Yuqori | **D** — Dependency Inversion | View'lar to'g'ridan-to'g'ri ORM, `pandas`, `openpyxl`, `csv` ga bog'liq; testda almashtirib bo'lmaydi |
| ARC-06 | Yuqori | Modulyarlik | `appone` ↔ `apptwo` **aylanma bog'liqlik** (`appone/models.py:2` `Guruh` ni import qiladi, `apptwo` esa `'appone.Oquvchi'` ga ishora qiladi). Ilova nomlari ma'nosiz (`appone`, `apptwo`); `INSTALLED_APPS` da `"markaz"` (config paketi) ro'yxatga olingan |
| ARC-07 | O'rta | DRY | Oy ro'yxati 5 joyda (`oy_lugat`, `oy_lugat2`, lokal `oy_lugat`, `oylar`, `oylar_uz`); `limit` + slice mantiqi 6 marta; `export_statistika`/`export_bugun` deyarli bir xil; o'chirish ishlovchilari |
| ARC-08 | O'rta | Validatsiya/xatolar | Formalar yo'q (faqat bitta ishlatilmagan `ModelForm`); `except Exception as e: messages.error(..., str(e))` ichki xatolarni foydalanuvchiga ko'rsatadi va diagnostikani yashiradi; log yo'q |
| ARC-09 | Past | Nomlash | `loginn`, `importt`, `Oquvchi_tahrir`, `oylik_tulov`, `export2/import2`; o'zbek/ingliz aralash; ikki xil URL uslubi (oxirgi `/` bor/yo'q) |

### 4.5. Ma'lumotlar bazasi (DB)

| ID | Daraja | Muammo |
|---|---|---|
| DB-01 | Yuqori | `CHECK` va `UNIQUE` cheklovlar yo'q: `foiz` 0–100, `summa > 0`, `(oquvchi, guruh, davr)` unikal, telefon formati |
| DB-02 | O'rta | Indekslar yo'q: `Tolov.sana`, `Tolov.oy`, `Tolov.oquvchi` (FK indeksi bor, kompozit yo'q) — statistika va qidiruv sekinlashadi |
| DB-03 | O'rta | Pul maydonlari turi har xil (BIZ-09); vaqt tamg'alari (`created_at/updated_at`) yo'q (`Oquvchi`, `Guruh`, `Oqituvchi`) |
| DB-04 | O'rta | 15 ta migratsiya ichida bir necha `remove_*`/`rename_*` — tarix shovqinli; yangi sxemaga o'tishda ma'lumotni saqlovchi (data) migratsiya kerak |
| DB-05 | O'rta | SQLite (bitta fayl) — ko'p foydalanuvchi va zaxira nusxasiz ishlatilmoqda; yozuvlar parallel kelsa BIZ-02 kuchayadi |
| DB-06 | Past | Telefon matn (`max_length=15/20`), bir joyda bo'sh joy bilan saqlangan (`'992348575 '`) — normallashtirish yo'q |

### 4.6. Frontend va shablonlar (FE)

| ID | Daraja | Muammo |
|---|---|---|
| FE-01 | O'rta | 34 shablondan **14 tasi** `base.html` ni kengaytirmaydi (`404`, `bolimlar`, `chek`, `fan_qoshish`, `fan_tahrir`, `guruh_update`, `login`, `oqituvchi_qoshish`, `oqituvchi_tahrir`, `oquvchi_qoshish2`, `oquvchi_tahrir`, `oquvchi_tolov_qabul`, `oquvchilar_ochirish`, `tolov_edit`) — har birida takroriy `<head>`/stil |
| FE-02 | O'rta | Bir loyihada **5 xil Bootstrap** (4.5.2; 5.3.0-alpha3; 5.3.0; 5.3.2; 5.3.3), 4 xil jQuery manbasi, hammasi CDN orqali. Internet uzilsa tizim ishlamaydi; ayni paytda `static/` ichida 102 MB (AdminLTE, 99 ta `.map`, ko'p ishlatilmagan plaginlar) |
| FE-03 | O'rta | `import.html` va `import_oquvchi.html` — ro'yxat sahifalarining nusxasi: ichidagi JS mavjud bo'lmagan `/oquvchi_ochir/<id>/` ga yo'naltiradi (404) |
| FE-04 | O'rta | Mijoz tomonidagi qidiruv (`searchInput`) faqat ekranda ko'rinadigan (limit 20) qatorlarni filtrlaydi — foydalanuvchi qolganlarini "yo'q" deb o'ylaydi |
| FE-05 | Past | URL'lar qo'lda yozilgan (≈ 50 ta `href="/…"`), `{% url %}` kam; Excel shablonlari (`.xlsx`) `templates/` ichida (statik/media bo'lishi kerak); inline JS; faol menyu belgisi yo'q |
| FE-06 | Past | Bosh sahifa menyusida chiqish tugmasi yo'q (SEC-04); i18n yo'q (`LANGUAGE_CODE='en-us'`) |

### 4.7. Unumdorlik (PERF)

| ID | Daraja | Joyi | Muammo |
|---|---|---|---|
| PERF-01 | O'rta | `guruh_oquvchi_qoshish.html:179` | `{% if i in guruh.oquvchi.all %}` har bir o'quvchi qatorida alohida so'rov (N+1): 399 o'quvchi = 399 so'rov |
| PERF-02 | O'rta | `apptwo/views.py:468-478` | `export_tolov` `select_related` siz — har qator uchun 4 ta qo'shimcha so'rov |
| PERF-03 | Past | `views` | Ko'p ro'yxatlar paginatsiyasiz (`[:limit]` slice, tartibsiz — `Paginator` ogohlantirishi); import qatorma-qator yoziladi (`bulk_create` yo'q) va butun `pandas` faqat oddiy Excel uchun ishlatilmoqda |

### 4.8. Repozitoriy, muhit va jarayon (OPS)

| ID | Daraja | Muammo |
|---|---|---|
| OPS-01 | Yuqori | `db.sqlite3` va shaxsiy ma'lumotlar kodga qo'shilgan (SEC-05); `.gitignore` yo'q |
| OPS-02 | O'rta | `qo'shimch`: `.venv` (Windows, 13 MB, ichida faqat pip), `.idea/`, 268 ta `.pyc`/`__pycache__`, commit'siz `.git` — hammasi `.gitignore` da bo'lishi kerak |
| OPS-03 | O'rta | `requirements.txt` yo'q (kod ishlatadi: Django 5.1.4, pandas, openpyxl); `README.md` — UTF-16 kodlashda bitta qator; `main.py` — PyCharm namunasi |
| OPS-04 | O'rta | `templates.zip` — shablonlarning **eski nusxasi** (2025-04, `partials/` papkasi bor, `guruh.html` ichida Lorem ipsum matni; joriy kod `shablonlar/` dan foydalanadi). Chalkashlik manbai |
| OPS-05 | O'rta | Python versiyasi nomuvofiq: venv — 3.14.5, `.idea` — 3.11; Django 5.1 rasman Python 3.10–3.13 ni qo'llaydi; 3.14 uchun Django'ning yangiroq (5.2.x) versiyasi kerak bo'ladi — rasmiy hujjatdan tekshiring |
| OPS-06 | O'rta | Testlar yo'q (hamma `tests.py` bo'sh), CI yo'q, `LOGGING` yo'q, zaxira nusxa strategiyasi yo'q |
| OPS-07 | Past | `apptwo/views.py:637` — `print` bilan xatolik; hech qanday monitoring/Sentry |

---

## 5. Tuzatish tartibi (tavsiya)

1. **Darhol (1–2 kun):** SEC-01, SEC-02, SEC-04, SEC-05/OPS-01, BUG-01…05 va BIZ-07 — tez va xavfsiz tuzatiladi.
2. **Moliya yadrosi (BIZ-01…06, 09…11):** maosh balansini jurnal (ledger) asosiga o'tkazish — bu eng muhim qayta ishlash.
3. **Model va arxitektura (BIZ-05, 08, 13; ARC, DB):** `STRUKTURE.md` dagi yangi sxemaga o'tish, ma'lumotni migratsiya qilish.
4. **Frontend/Testlar/DevOps (FE, PERF, OPS).**

Batafsil ish rejasi — `TD.md`; maqsadli struktura va SOLID bo'yicha kod joylashuvi — `STRUKTURE.md`.
