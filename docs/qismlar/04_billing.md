# 4-QISM — Billing: to'lov, o'qituvchi maoshi (ledger), chiqim

**Maqsad:** pul oqimini to'g'ri va tekshiriladigan qilish. **Loyihaning eng muhim qismi.**
**Oldingi qism:** 3-qism (`Yozilish`, `Guruh.oqituvchi`). **Taxminiy vaqt:** 5–7 kun.

## Nima quriladi
```
apps/billing/
  models.py          Tolov, MaoshOperatsiyasi (ledger), Chiqim
  forms.py           TolovForm, ChiqimForm
  repositories.py    TolovRepository, LedgerRepository
  policies.py        ShareCalculator (PercentShare)
  services/          payment_service.py, payout_service.py, ledger_service.py
  views.py urls.py   templates/billing/ (tolov_qabul, tolov_royxati, chek, maosh)
  container.py       service'larni yig'ish (kompozitsiya ildizi)
```
Asosiy g'oya: **modelning `save()` da yon ta'sir yo'q.** Maosh balansi = `SUM(ledger.summa)`. Tahrir = bekor qilish (storno) + yangi to'lov.

## Bartaraf etiladigan masalalar (TZ)
| ID | Mazmuni |
|---|---|
| BIZ-01 | `Tolov.save()` har safar ulushni qayta qo'shadi |
| BIZ-02 | `Chiqimlar.save()` qayta ayiradi; parallel so'rovlar (`select_for_update`) |
| BIZ-03 | Maosh — oddiy maydon, jurnal yo'q |
| BIZ-04 | Real balans farqi (3 334 000 ↔ 568 000) — buxgalter bilan qo'lda aniqlash |
| BIZ-06 | Serverda tekshiruv yo'q (`summa > 0`, o'quvchi shu guruhda, o'qituvchi guruhniki) |
| BIZ-09 | Pul turlari aralash (`Decimal`/`float`/`int`) → yagona `MoneyField` |
| BIZ-10 | Oy matn → `davr` DateField; o'zbekcha oy nomlari `Period` dan |
| BIZ-11 | Takroriy to'lov → `UNIQUE(yozilish, davr)` (bekor qilinmaganlar uchun) |
| BIZ-12 | Qarz va chegirma hisobi |
| BIZ-14 | Vaqt zonasi |
| BUG-02 | `oquvchi__fam` → `oquvchi__familiya__icontains` |
| BUG-10 | `dan/gacha` filtrida oxirgi kunni qamrash |
| BUG-11 | `ChiqimView` xatoda to'liq kontekst bilan chizsin |
| BUG-14 | `sana=now()` va `auto_now_add` ziddiyati |
| SEC-07 | Audit jurnali (kim, qachon, nimani o'zgartirdi) |
| SEC-09 | Chek sahifasi: rol tekshiruvi, ketma-ket ID o'rniga UUID |
| DB-01, DB-02 | `CHECK summa > 0`, indekslar (`davr`, `tolangan_vaqt`) |

## Vazifalar
- [x] Modellar + cheklovlar; `Period`/`davr`
- [x] `PercentShare` (`Decimal`, ROUND_HALF_UP)
- [x] `PaymentService.accept / cancel` (`transaction.atomic`)
- [x] `PayoutService.pay` (balansdan oshsa rad etiladi, `select_for_update`)
- [x] `LedgerService`: `accrue`, `reverse_for`, `balance`
- [x] Formalar va view'lar; rol: faqat `admin`/`kassir`
- [x] To'lovni **bekor qilish** (POST, sabab bilan); tahrir o'rniga
- [x] Qarzdorlik hisoboti, maosh sahifasi (hisoblangan / to'langan / qoldiq)
- [x] Chek (UUID havola)
- [x] Audit (`django-simple-history` yoki o'z modeli)
- [x] Testlar (quyida)

## Majburiy testlar
- oddiy to'lov; takroriy rad etiladi; 0/manfiy summa rad etiladi; boshqa guruh o'quvchisi rad etiladi
- bekor qilish balansni to'g'ri tiklaydi; tahrir balansni ikki marta hisoblamaydi
- `oqituvchi.balans == SUM(ledger)`; maosh to'lash balansdan oshsa rad etiladi
- parallel to'lovlar (transaction test)
- Maqsad: `billing` services qamrovi ≥ 90 %

## Eski koddan nima olinadi (`legacy/`)
- `apptwo/models.py` (`Tolov`), `appone/models.py` (`Chiqimlar`) — **mantiqni emas, faqat maydonlarni**
- `apptwo/views.py` (`OquvchiToLovQabulView`, `TolovEditView`, `TolovRoyxatiView`, `chek`), `appone/views.py` (`ChiqimView`, `oqituvchi_tolov`)
- `templates/oquvchi_tolov_qabul.html`, `tolov_royxati.html`, `tolov_edit.html`, `chek.html`, `oqituvchilar_maoshi.html`, `oqituvchilarga_tolov.html`

## Qabul mezoni
1. Har qanday o'zgarishdan keyin `balans == SUM(ledger)`.
2. Takroriy to'lov bazaning o'zida imkonsiz.
3. Hech bir modelning `save()` boshqa model holatini o'zgartirmaydi.

## Bajarilgan ishlar (eslatmalar)
- **Ledger o'zgarmas:** `MaoshOperatsiyasi` va `AuditJurnali` — `core.models.AppendOnlyModel` (`save()` qayta, `delete()`, ommaviy `update()/delete()` — `ImmutableRecordError`).
- **Balans:** `Oqituvchi.balans` = `SUM(ledger.summa)` (teskari bog'lanish orqali; `teachers` billing'ni import qilmaydi).
- **Tahrir yo'q:** `PaymentService.cancel` (sabab majburiy) + yangi `accept`. Admin panel — faqat o'qish (pul yozuvlari service'siz yaratilmaydi).
- **Audit:** o'z modeli `AuditJurnali` (to'lov qabul, bekor, maosh to'lash).
- **Rollar:** `apps/billing/permissions.py` (hozir `admin` va `kassir`; kuzatuvchi — 403).
- **Qisman to'lov** qabul qilinadi (qarz hisobotida qoldiq ko'rinadi); bir oyga bitta amaldagi to'lov, to'g'rilash uchun bekor qilib qayta qabul qilinadi.
- **Qarzdorlik** joriy holatga qarab: faqat `faol` yozilishlar, hozirgi guruh narxi va chegirma bo'yicha (narx tarixi saqlanmaydi).
- **BIZ-04** (haqiqiy balans farqi) — buxgalter bilan qo'lda aniqlanadi; 6-qismdagi ko'chirishda `tuzatish` yozuvi bilan kiritiladi.
- Parallellik testlari (`test_concurrency.py`) faqat `select_for_update` bor bazada (PostgreSQL) ishlaydi; SQLite'da o'tkazib yuboriladi.
