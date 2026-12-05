# ADR 0005 — Eski ma'lumotni ko'chirish: toza sxema + skript

**Holat:** qabul qilingan · **Masalalar:** DB-04, BIZ-04, SEC-05

- Eski 15 migratsiya ko'chirilmaydi: yangi sxema toza boshlanadi, ma'lumot `scripts/migrate_legacy_data.py`
  orqali o'tadi. Eski baza FAQAT o'qish rejimida ochiladi va repoga qo'shilmaydi (shaxsiy ma'lumot).
- Skript uch bosqichli: reja (hech narsa yozmaydi) → noaniqliklarni qo'lda hal qilish → yuklash
  (bo'sh bazaga, bitta tranzaksiya, eski bilan solishtirish; mos kelmasa rollback).
- Noaniq holat (guruhning fani/o'qituvchisi, takroriy to'lov, tanib bo'lmaydigan oy) JIMGINA taxmin
  qilinmaydi — yuklashni to'xtatadi va qaror kutadi.
- Eski `maosh` bilan hisob farqi (BIZ-04) avtomatik "tuzatilmaydi": buxgalter tasdiqlagandan keyin
  (`--tuzatish-tasdiqlangan --tuzatish-izoh`) har o'qituvchiga bitta `tuzatish` yoziladi.
- Hisobotda o'quvchilar faqat ID bilan ko'rsatiladi (shaxsiy ma'lumotsiz).
