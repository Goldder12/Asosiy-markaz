# ADR 0003 — Rollar va ruxsatlar

**Holat:** qabul qilingan · **Masala:** SEC-03, SEC-09

Rollar: `admin`, `kassir`, `kuzatuvchi` (`Profile.role`); superuser — admin. Roli yo'q foydalanuvchi
kirsa ham himoyalangan sahifalarda 403 oladi. Har bir view `RolePermissionMixin` va `allowed_roles`
bilan; ruxsat jadvallari app'ning `permissions.py`/`views.py` sarlavhasida bitta joyda.
Pul bilan ishlash (to'lov, maosh, chek, eksport) — faqat `admin` va `kassir`. O'zgartiruvchi amallar
faqat POST + CSRF. Chek — ketma-ket ID emas, UUID bo'yicha va rol tekshiruvi bilan.
