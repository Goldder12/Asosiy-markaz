# 1-QISM — Poydevor: repo, sozlamalar, core, kirish/chiqish

**Maqsad:** loyihaning xavfsiz va toza asosini qurish. Qolgan 5 qism shu asosga tayanadi.
**Oldingi qism:** yo'q (boshlanish). **Taxminiy vaqt:** 3–4 kun.

## Nima quriladi
```
config/settings/{base,dev,prod}.py   config/urls.py (faqat include)   config/wsgi.py  asgi.py
apps/core/        TimeStampedModel, Period (oy nomlari — bitta manba), MoneyField,
                  validators (telefon, foiz), permissions (rollar), pagination mixin, exceptions
apps/accounts/    login, logout (POST), Profile.role (admin / kassir / kuzatuvchi)
templates/        base.html (yagona), partials/ (navbar, messages, pagination), auth/login.html, errors/404,500
static/           app.css, app.js, vendor/ (faqat Bootstrap + ikonalar, lokal)
```

## Bartaraf etiladigan masalalar (TZ)
| ID | Mazmuni |
|---|---|
| SEC-01 | `SECRET_KEY`/`DEBUG`/`ALLOWED_HOSTS` `.env` ga; eski ochiq kalitni almashtirish |
| SEC-03 | Rollar va ruxsatlar |
| SEC-04 | Logout yo'q; login'da `next`, urinish cheklovi |
| SEC-05, OPS-01 | `db.sqlite3` repoga tushmasin; `.gitignore` |
| SEC-06 | `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, HSTS (prod) |
| OPS-02…05 | `.venv`/`.idea` repoda emas; `requirements.txt`; UTF-8 `README`; Python versiyasi |
| BUG-12, BIZ-14 | `STATIC_ROOT`, `TIME_ZONE='Asia/Tashkent'`, `LANGUAGE_CODE='uz'` |
| ARC-06 | `appone`/`apptwo` o'rniga ma'noli app nomlari |
| ARC-07 | Oy nomlari 5 joyda emas, bitta `Period` da |
| FE-01, FE-02 (poydevor) | Yagona `base.html`, bitta Bootstrap versiyasi, offline |

## Vazifalar (tartib bilan)
- [ ] `git init`; birinchi commit tozalangan holda (`.gitignore` tayyor)
- [ ] Virtual muhit: `python -m venv .venv`, `pip install -r requirements.txt` (Python 3.12 tavsiya)
- [x] `django-admin startproject config .`; `settings` ni `base/dev/prod` ga bo'lish; sirlar `.env` dan
- [x] `apps/core`: `TimeStampedModel`, `Period` + `OY_NOMLARI`, `MoneyField` (Decimal 12,0), telefon va foiz validatorlari, `DomainError` istisnolari
- [x] `apps/accounts`: `Profile.role`, `RolePermissionMixin`, login (`next` bilan), logout (POST), urinish cheklovi
- [x] `base.html` + partial'lar (navbar chiqish tugmasi bilan, xabarlar, paginatsiya, o'chirishni tasdiqlash modali)
- [x] `404.html`, `500.html`, `LOGGING`
- [x] Prod sozlamalari: cookie secure, HSTS, `STATIC_ROOT`
- [x] `ruff` sozlash (`import *` taqiq)

## Eski koddan nima olinadi (`legacy/`)
- `legacy/templates/login.html`, `404.html`, `base.html` — faqat g'oya sifatida, nusxa emas
- `legacy/markaz/settings.py` — faqat `INSTALLED_APPS` va `humanize` ni solishtirish uchun

## Qabul mezoni
1. `python manage.py check --deploy` ogohlantirishsiz.
2. Kodda sir yo'q; login → bosh sahifa → logout ishlaydi.
3. Rolsiz foydalanuvchi himoyalangan sahifaga kira olmaydi.
4. Bitta `base.html`, bitta Bootstrap, internetsiz ochiladi.
