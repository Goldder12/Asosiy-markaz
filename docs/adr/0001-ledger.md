# ADR 0001 — O'qituvchi balansi: o'zgarmas jurnal (ledger)

**Holat:** qabul qilingan · **Masalalar:** BIZ-01, BIZ-02, BIZ-03, BIZ-04

## Kontekst
Eski loyihada `Oqituvchi.maosh` oddiy maydon edi; `Tolov.save()` va `Chiqimlar.save()` uni har
saqlashda qayta o'zgartirar, tahrir ulushni ikki marta hisoblar, parallel so'rovlar bir balansni
ikki marta o'qir edi. Hisob tarixi yo'q, audit imkonsiz.

## Qaror
- Balans saqlanmaydi: `balans = SUM(MaoshOperatsiyasi.summa)`.
- Jurnal faqat QO'SHILADI (`AppendOnlyModel`): `save()` yangilashni, `delete()`/`update()` ni rad etadi.
  Xato bo'lsa — teskari `storno` yozuvi.
- Turlar: `hisoblangan` (> 0), `tolangan` (< 0), `storno`, `tuzatish` (± ).
- Modellarning `save()` da boshqa modelga yon ta'sir yo'q; barcha pul amali `services/` da, bitta
  tranzaksiyada. To'lovni tahrirlash yo'q: bekor qilish (storno) + yangi qabul.
- Maosh to'lashda o'qituvchi qatori `select_for_update` bilan qulflanadi, balans tekshiriladi.
- Ulush qoidasi `ShareCalculator` strategiyasi (hozir `PercentShare`, ROUND_HALF_UP).

## Oqibatlar
+ Har so'm izlanadi; balans hech qachon "siljimaydi"; parallel to'lovlar xavfsiz.
− Balans har safar yig'indi sifatida hisoblanadi (indeks `oqituvchi, davr` bor; hajm kichik).
− Eski `maosh` bilan hisob farqi alohida hal qilinadi (ADR 0005, `docs/kochirish.md`).
