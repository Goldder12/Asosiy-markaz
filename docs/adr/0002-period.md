# ADR 0002 — Oy: matn emas, `Period` va `DateField`

**Holat:** qabul qilingan · **Masalalar:** BIZ-10, BIZ-14, ARC-07

Eski bazada oy matn ("May", "Decabr") edi, qidiruv esa inglizcha `strftime('%B')` ishlatardi —
"to'lagan" belgisi deyarli hech qachon mos kelmasdi.

**Qaror:** to'lov va chiqimda `davr` — oyning 1-kuni (`DateField`); kodda `Period(yil, oy)` qiymat
obyekti, oy nomlarining BITTA manbai `apps/core/periods.py`. Locale ishlatilmaydi. "Bugun/joriy oy" —
`timezone.localdate()` (Asia/Tashkent, `USE_TZ=True`). Bir yozilish uchun bir oyga bitta amaldagi
to'lov — bazadagi qisman `UNIQUE` (bekor qilinmaganlar uchun).
