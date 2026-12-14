# STRUKTURE.md — "Asosiy markaz": maqsadli struktura, ma'lumotlar modeli va SOLID

> Bu hujjat **taklif etilayotgan** (maqsadli) arxitekturani tasvirlaydi. Hozirgi holat va xatolar — `TZ.md`, bajarish rejasi — `TD.md`.
> Loyiha nomlari (Oquvchi, Oqituvchi, Fan, Guruh, Tolov, Chiqim) saqlab qolindi, shunda jamoa uchun tanish bo'lib qoladi.

---

## 1. Tamoyillar

| Prinsip | Loyihada qanday ko'rinadi |
|---|---|
| **S** — bitta mas'uliyat | View faqat HTTP; forma — validatsiya; service — biznes qoida; repository — so'rovlar; exporter — fayl formati |
| **O** — kengaytirishga ochiq | Yangi eksport formati/hisobot/to'lov qoidasi = yangi klass, mavjud kodga tegmaydi |
| **L** — almashtirish mumkinligi | Barcha exporter/repository ilovalari bir xil interfeysga amal qiladi; `save()` yon ta'sirsiz |
| **I** — kichik interfeyslar | `Reader`, `Writer`, `Exporter`, `PaymentPolicy` kabi tor `Protocol`lar; `import *` yo'q |
| **D** — abstraksiyaga bog'liqlik | Service konstruktor orqali repository/exporter oladi; testda soxta (fake) bilan almashtiriladi |

Qatlamlar (yuqoridan pastga, faqat pastga bog'liq):

```
 views / urls            ← HTTP, shablon
     ↓
 forms                   ← kiruvchi ma'lumot validatsiyasi
     ↓
 services                ← biznes qoidalar, tranzaksiya chegarasi
     ↓
 repositories (selectors)← ORM so'rovlar
     ↓
 models                  ← faqat maydonlar, cheklovlar, oddiy xossalar
```

---

## 2. Maqsadli papka strukturasi

```
asosiy_markaz/
├── manage.py
├── README.md                      # UTF-8, o'rnatish va ishga tushirish
├── .gitignore                     # .venv, .idea, __pycache__, *.sqlite3, .env, media/
├── .env.example                   # SECRET_KEY, DEBUG, ALLOWED_HOSTS, DATABASE_URL
├── pyproject.toml                 # ruff, black, pytest sozlamalari
├── requirements/
│   ├── base.txt                   # Django, openpyxl, python-dotenv/environ
│   ├── dev.txt                    # pytest, pytest-django, factory-boy, ruff
│   └── prod.txt                   # gunicorn, whitenoise, psycopg
├── docker-compose.yml             # (ixtiyoriy) web + postgres
│
├── config/                        # (hozirgi `markaz/` paketi nomi o'zgaradi)
│   ├── settings/
│   │   ├── base.py
│   │   ├── dev.py
│   │   └── prod.py
│   ├── urls.py                    # faqat include(...)
│   ├── asgi.py
│   └── wsgi.py
│
├── apps/
│   ├── core/                      # umumiy, biznesga bog'liq bo'lmagan qism
│   │   ├── models.py              # TimeStampedModel (abstract)
│   │   ├── enums.py               # Daraja
│   │   ├── periods.py             # Period (oy/yil) qiymat obyekti, oy nomlari (bitta manba)
│   │   ├── money.py               # MoneyField, yaxlitlash qoidasi
│   │   ├── validators.py          # telefon, foiz 0–100
│   │   ├── permissions.py         # RolePermissionMixin, rollar
│   │   ├── pagination.py          # limit/qidiruv uchun bitta mixin
│   │   ├── exceptions.py          # DomainError, InsufficientBalance, DuplicatePayment
│   │   └── templatetags/ui.py
│   │
│   ├── accounts/                  # login / logout / foydalanuvchi rollari
│   │   ├── views.py  urls.py  forms.py  models.py (Profile.role)
│   │   └── tests/
│   │
│   ├── students/                  # O'quvchilar
│   │   ├── models.py              # Oquvchi
│   │   ├── forms.py               # OquvchiForm
│   │   ├── repositories.py        # OquvchiRepository
│   │   ├── services.py            # OquvchiService (yaratish, arxivlash)
│   │   ├── views.py  urls.py
│   │   ├── templates/students/
│   │   └── tests/
│   │
│   ├── teachers/                  # O'qituvchilar
│   │   ├── models.py              # Oqituvchi
│   │   ├── forms.py  repositories.py  services.py  views.py  urls.py
│   │   ├── templates/teachers/
│   │   └── tests/
│   │
│   ├── courses/                   # Fan, Guruh, Yozilish (Enrollment)
│   │   ├── models.py              # Fan, Guruh, Yozilish
│   │   ├── forms.py  repositories.py
│   │   ├── services.py            # GuruhService, YozilishService
│   │   ├── views.py  urls.py
│   │   ├── templates/courses/
│   │   └── tests/
│   │
│   ├── billing/                   # Pul oqimi (eng muhim modul)
│   │   ├── models.py              # Tolov, MaoshOperatsiyasi (ledger), Chiqim
│   │   ├── forms.py               # TolovForm, ChiqimForm
│   │   ├── repositories.py        # TolovRepository, LedgerRepository
│   │   ├── policies.py            # ShareCalculator (o'qituvchi ulushi qoidasi)
│   │   ├── services/
│   │   │   ├── payment_service.py # to'lov qabul / tahrir / bekor qilish
│   │   │   ├── payout_service.py  # maosh to'lash
│   │   │   └── ledger_service.py  # balans hisobi
│   │   ├── views.py  urls.py
│   │   ├── templates/billing/     # tolov_qabul, tolov_royxati, chek, maosh
│   │   └── tests/
│   │
│   ├── reports/                   # Statistika va diagrammalar (faqat o'qiydi)
│   │   ├── selectors.py           # RevenueSelector (guruhlab, oylab, fanlab)
│   │   ├── views.py  urls.py
│   │   ├── templates/reports/
│   │   └── tests/
│   │
│   └── exchange/                  # Import / Export (Excel, CSV)
│       ├── interfaces.py          # Exporter, Importer (Protocol)
│       ├── registry.py            # nom → klass ro'yxati (OCP)
│       ├── exporters/
│       │   ├── base.py            # TabularExporter (shablon usul)
│       │   ├── xlsx.py  csv.py
│       │   └── datasets.py        # OquvchiDataset, TolovDataset, GuruhDataset
│       ├── importers/
│       │   ├── base.py            # validatsiya + tranzaksiya + xato hisoboti
│       │   └── oquvchi.py  oqituvchi.py  guruh.py
│       ├── views.py  urls.py
│       └── tests/
│
├── templates/                     # umumiy
│   ├── base.html                  # yagona asos: bitta Bootstrap versiyasi
│   ├── partials/                  # navbar, messages, pagination, confirm_delete_modal
│   ├── auth/login.html
│   └── errors/404.html  500.html
│
├── static/
│   ├── css/app.css
│   ├── js/app.js
│   └── vendor/                    # faqat ishlatiladigan: bootstrap, chart.js, (offline uchun)
├── media/
│   └── import_templates/          # oquvchi_shablon.xlsx, oqituvchi_shablon.xlsx (hozir templates/ ichida)
├── scripts/
│   └── migrate_legacy_data.py     # eski bazadan yangi sxemaga o'tkazish
└── docs/
    ├── TZ.md  TD.md  STRUKTURE.md
    └── adr/                       # arxitektura qarorlari
```

### 2.1. Hozirgi → yangi: ko'chirish xaritasi

| Hozir | Yangi joy |
|---|---|
| `appone.models.Oquvchi` | `apps/students/models.py` |
| `appone.models.Oqituvchi` | `apps/teachers/models.py` |
| `appone.models.Fan`, `apptwo.models.Guruh` | `apps/courses/models.py` |
| `apptwo.models.Tolov` | `apps/billing/models.py` |
| `appone.models.Chiqimlar` | `apps/billing/models.py` (`Chiqim` + ledger) |
| `appone/views.py` (Oqituvchi*, Oquvchi*, Fan*) | tegishli app'ning `views.py` |
| `apptwo/views.py` (Guruh*) | `apps/courses/views.py` |
| `apptwo/views.py` (Tolov*, chek) | `apps/billing/views.py` |
| `apptwo/views.py` (Stat*, chart) | `apps/reports/` |
| `export_*`, `import_*`, `ExportView`, `ImportView` | `apps/exchange/` |
| `loginn`, `bolimlar` | `apps/accounts/`, `core` |
| `markaz/` (config) | `config/` |
| `templates.zip` | **o'chiriladi** |
| `templates/shablonlar/*.xlsx` | `media/import_templates/` |

---

## 3. Ma'lumotlar bazasi modeli (jadvallar)

### 3.1. ER-diagramma

```mermaid
erDiagram
    OQUVCHI ||--o{ YOZILISH : "yoziladi"
    GURUH   ||--o{ YOZILISH : "o'quvchilari"
    FAN     ||--o{ GURUH : "tegishli"
    OQITUVCHI ||--o{ GURUH : "o'qitadi"
    YOZILISH ||--o{ TOLOV : "to'lovlari"
    TOLOV   ||--o{ MAOSH_OPERATSIYASI : "ulush"
    OQITUVCHI ||--o{ MAOSH_OPERATSIYASI : "hisobi"
    OQITUVCHI ||--o{ CHIQIM : "maosh to'lovi"
    CHIQIM  ||--o| MAOSH_OPERATSIYASI : "ayirma"
    USER    ||--o{ TOLOV : "qabul qildi"
    USER    ||--o{ CHIQIM : "to'ladi"
```

### 3.2. Jadvallar

Barcha jadvallarda: `id` (BigAutoField), `created_at`, `updated_at` (`TimeStampedModel`).
Pul maydonlari: `DecimalField(max_digits=12, decimal_places=0)` — bitta `MoneyField` orqali (so'm).

**`students_oquvchi`**

| Maydon | Tur | Izoh |
|---|---|---|
| ism, familiya | CharField(100) | |
| manzil | TextField | blank |
| maktab | CharField(200) | |
| telefon | CharField(20) | validator: `+998XXXXXXXXX`, normallashtiriladi |
| ota_onasi | CharField(200) | null=True |
| ota_ona_telefon | CharField(20) | null=True |
| holat | CharField choices (`faol`, `arxiv`) | **yangi** — o'chirish o'rniga arxivlash |
| ~~oylik_tulov~~ | — | **olib tashlanadi**: narx guruhda (`Guruh.narx`), individual chegirma — `Yozilish.chegirma` |

Indeks: `(familiya, ism)`, `telefon`.

**`teachers_oqituvchi`**

| Maydon | Tur | Izoh |
|---|---|---|
| ism | CharField(100) | |
| telefon | CharField(20) | `tel` o'rniga |
| foiz | DecimalField(5,2) | `CHECK 0 ≤ foiz ≤ 100` |
| faol | BooleanField | |
| ~~maosh~~ | — | **olib tashlanadi**: balans = ledger yig'indisi (`balans` xossasi) |

**`courses_fan`**: `nomi` (CharField 100, **unique**).

**`courses_guruh`**

| Maydon | Tur | Izoh |
|---|---|---|
| nomi | CharField(100) | unique |
| fan | FK → Fan (PROTECT) | **yangi**: "bir guruh — bir fan" qoidasi bazada |
| oqituvchi | FK → Oqituvchi (PROTECT) | **yangi**: o'qituvchi to'g'ridan-to'g'ri guruhga |
| daraja | CharField choices (`Daraja`) | Katta / O'rta / Kichik |
| narx | DecimalField (MoneyField) | oylik narx |
| kutish | BooleanField | "kutish ro'yxatida" |
| faol | BooleanField | |

**`courses_yozilish`** (hozirgi `apptwo_guruh_oquvchi` M2M o'rniga `through` jadval)

| Maydon | Tur | Izoh |
|---|---|---|
| oquvchi | FK → Oquvchi (PROTECT) | |
| guruh | FK → Guruh (PROTECT) | |
| boshlangan | DateField | |
| tugagan | DateField, null | |
| chegirma | DecimalField(5,2) default 0 | foiz |
| holat | choices (`faol`, `toxtatilgan`, `tugagan`) | |

Cheklov: `UNIQUE (oquvchi, guruh)` (faol yozuv uchun `UniqueConstraint(condition=holat='faol')`).

**`billing_tolov`**

| Maydon | Tur | Izoh |
|---|---|---|
| yozilish | FK → Yozilish (PROTECT) | **fan/guruh/o'qituvchi/o'quvchi shu orqali** — 3 ta ortiqcha FK yo'qoladi |
| davr | DateField (oyning 1-kuni) | `oy` matni o'rniga; `Period` qiymat obyekti bilan |
| summa | MoneyField | `CHECK summa > 0` |
| tolangan_vaqt | DateTimeField (aware) | |
| qabul_qilgan | FK → User (PROTECT) | |
| bekor_qilingan | DateTimeField, null | o'chirish o'rniga bekor qilish (storno) |
| izoh | CharField, blank | |

Cheklov: `UNIQUE (yozilish, davr) WHERE bekor_qilingan IS NULL`. Indekslar: `davr`, `tolangan_vaqt`.

**`billing_maosh_operatsiyasi`** (ledger — o'zgarmas jurnal, faqat qo'shiladi)

| Maydon | Tur | Izoh |
|---|---|---|
| oqituvchi | FK → Oqituvchi (PROTECT) | |
| turi | choices (`hisoblangan`, `tolangan`, `tuzatish`, `storno`) | |
| summa | MoneyField (± ishorali) | hisoblangan > 0, tolangan < 0 |
| tolov | FK → Tolov, null | `hisoblangan` uchun |
| chiqim | FK → Chiqim, null | `tolangan` uchun |
| davr | DateField | |
| izoh | CharField | |
| created_at | DateTimeField | o'zgartirilmaydi |

`oqituvchi.balans = SUM(summa)`. Yozuv **o'chirilmaydi va tahrirlanmaydi** — xato bo'lsa `storno` qo'shiladi.

**`billing_chiqim`** (hozirgi `Chiqimlar`): `oqituvchi` FK, `summa` (`CHECK > 0`), `davr` DateField, `sana` (DateTime), `tolagan` FK→User, `izoh`.

**`accounts_profile`**: `user` OneToOne, `role` (`admin`, `kassir`, `oqituvchi_kuzatuvchi`).

### 3.3. Hozirgi sxemadan farqlar (qisqacha)

| Muammo (TZ) | Yechim |
|---|---|
| BIZ-05 o'qituvchi guruhga bog'lanmagan | `Guruh.oqituvchi` FK |
| BIZ-08 Fan↔Guruh M2M | `Guruh.fan` FK |
| BIZ-13 `through` yo'q | `Yozilish` |
| BIZ-03/04 balans — o'zgaruvchi maydon | `MaoshOperatsiyasi` ledger |
| BIZ-10/11 oy matn, unikallik yo'q | `davr` DateField + `UNIQUE` |
| BIZ-12 narx ikki joyda | faqat `Guruh.narx` + `Yozilish.chegirma` |
| BIZ-09 pul turlari | yagona `MoneyField` |
| DB-01 cheklovlar | `CHECK`/`UNIQUE` |

---

## 4. SOLID bo'yicha kod namunalari

### 4.1. S — bitta mas'uliyat: to'lov qabul qilish

```python
# apps/billing/views.py  — faqat HTTP
class TolovQabulView(LoginRequiredMixin, RolePermissionMixin, FormView):
    form_class = TolovForm
    template_name = "billing/tolov_qabul.html"
    allowed_roles = ("admin", "kassir")

    def form_valid(self, form):
        try:
            tolov = payment_service().accept(
                yozilish=form.cleaned_data["yozilish"],
                davr=form.cleaned_data["davr"],
                summa=form.cleaned_data["summa"],
                qabul_qilgan=self.request.user,
            )
        except DomainError as e:
            form.add_error(None, str(e))
            return self.form_invalid(form)
        return redirect("billing:chek", pk=tolov.pk)
```

```python
# apps/billing/forms.py — faqat kiruvchi ma'lumotni tekshiradi
class TolovForm(forms.Form):
    yozilish = forms.ModelChoiceField(queryset=Yozilish.objects.filter(holat="faol"))
    davr = PeriodField()
    summa = forms.DecimalField(min_value=1, decimal_places=0)
```

```python
# apps/billing/services/payment_service.py — biznes qoida + tranzaksiya
class PaymentService:
    def __init__(
        self, tolovlar: TolovRepository, ledger: LedgerService, share: ShareCalculator, clock: Clock
    ):
        self._tolovlar, self._ledger, self._share, self._clock = tolovlar, ledger, share, clock

    @transaction.atomic
    def accept(self, *, yozilish, davr, summa, qabul_qilgan) -> Tolov:
        if self._tolovlar.exists(yozilish, davr):
            raise DuplicatePayment(davr)
        tolov = self._tolovlar.add(
            yozilish=yozilish,
            davr=davr,
            summa=summa,
            qabul_qilgan=qabul_qilgan,
            vaqt=self._clock.now(),
        )
        ulush = self._share.for_teacher(yozilish.guruh.oqituvchi, summa)
        self._ledger.accrue(yozilish.guruh.oqituvchi, ulush, tolov=tolov)
        return tolov

    @transaction.atomic
    def cancel(self, tolov: Tolov, *, sabab: str) -> None:
        self._tolovlar.mark_cancelled(tolov, self._clock.now())
        self._ledger.reverse_for(
            tolov, izoh=sabab
        )  # storno — balans qayta hisoblanmaydi, tuzatiladi
```

> Shu bilan **BIZ-01** hal bo'ladi: modelning `save()` da yon ta'sir yo'q; tahrir = `cancel` + yangi `accept`.

### 4.2. O — kengaytirishga ochiq: o'qituvchi ulushi qoidasi va eksport

```python
# apps/billing/policies.py
class ShareCalculator(Protocol):
    def for_teacher(self, oqituvchi: Oqituvchi, summa: Decimal) -> Decimal: ...


class PercentShare:
    def for_teacher(self, oqituvchi, summa):
        return (summa * oqituvchi.foiz / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


# Ertaga: FixedShare, TieredShare — mavjud kodga tegmasdan qo'shiladi
```

```python
# apps/exchange/registry.py
EXPORTERS: dict[str, type[Exporter]] = {}


def register(name):
    def deco(cls):
        EXPORTERS[name] = cls
        return cls

    return deco


# apps/exchange/exporters/datasets.py
@register("oquvchi")
class OquvchiDataset(TabularExporter):
    headers = ["Ism", "Familiya", "Telefon", "Guruhlar"]

    def rows(self): ...
```

`ExportView` esa faqat `EXPORTERS[model_type]` ni chaqiradi — yangi eksport = yangi klass (`if/elif` yo'q).

### 4.3. L — Liskov: bir xil kontrakt

```python
# apps/exchange/interfaces.py
class Exporter(Protocol):
    content_type: str
    filename: str

    def write(self, out: IO[bytes]) -> None: ...


# XlsxExporter va CsvExporter bir-birining o'rniga ishlatiladi; view farqni bilmaydi
```

Modellarda `save()` o'zgartirilmaydi; biznes yon ta'sir — faqat service'larda. `Model.save()` yana idempotent.

### 4.4. I — kichik interfeyslar

```python
class TolovReader(Protocol):
    def exists(self, yozilish, davr) -> bool: ...
    def for_period(self, davr) -> QuerySet[Tolov]: ...


class TolovWriter(Protocol):
    def add(self, **kw) -> Tolov: ...
    def mark_cancelled(self, tolov, when) -> None: ...
```

`reports` faqat `TolovReader` (yoki `selectors`) ni biladi — yozish metodlariga kirishi yo'q. `from x import *` taqiqlanadi (ruff `F403`).

### 4.5. D — abstraksiyaga bog'liqlik

```python
# apps/billing/container.py (oddiy kompozitsiya ildizi)
def payment_service() -> PaymentService:
    return PaymentService(
        tolovlar=DjangoTolovRepository(),
        ledger=LedgerService(DjangoLedgerRepository()),
        share=PercentShare(),
        clock=SystemClock(),
    )
```

Testda:

```python
def test_duplicate_payment_rejected():
    svc = PaymentService(FakeTolovRepo(existing=True), FakeLedger(), PercentShare(), FixedClock())
    with pytest.raises(DuplicatePayment):
        svc.accept(yozilish=y, davr=Period(2026, 12), summa=Decimal(250000), qabul_qilgan=u)
```

### 4.6. Qiymat obyekti: bitta "oy" manbai (ARC-07)

```python
# apps/core/periods.py
OY_NOMLARI = (
    "Yanvar",
    "Fevral",
    "Mart",
    "Aprel",
    "May",
    "Iyun",
    "Iyul",
    "Avgust",
    "Sentyabr",
    "Oktyabr",
    "Noyabr",
    "Dekabr",
)


@dataclass(frozen=True, order=True)
class Period:
    yil: int
    oy: int

    def first_day(self) -> date:
        return date(self.yil, self.oy, 1)

    def __str__(self):
        return f"{OY_NOMLARI[self.oy - 1]} {self.yil}"

    @classmethod
    def from_date(cls, d: date):
        return cls(d.year, d.month)
```

Locale (`strftime('%B')`) ishlatilmaydi; "bugun/joriy oy" `timezone.localdate()` (Asia/Tashkent) bilan.

---

## 5. URL tuzilmasi (maqsadli)

```
/                         → accounts:login          /chiqish/       → accounts:logout (POST)
/oquvchilar/              → students:list           /oquvchilar/<pk>/…  (detail, edit, arxivlash — POST)
/oqituvchilar/            → teachers:list           /oqituvchilar/<pk>/balans/
/fanlar/  /guruhlar/      → courses:*               /guruhlar/<pk>/oquvchilar/ (qo'shish/olib tashlash — alohida POST)
/tolovlar/                → billing:list            /tolovlar/qabul/<yozilish_pk>/   /tolovlar/<pk>/chek/   /tolovlar/<pk>/bekor/ (POST)
/maosh/<oqituvchi_pk>/    → billing:payout
/hisobotlar/              → reports:dashboard       /hisobotlar/data.json
/almashinuv/eksport/<nom>/  /almashinuv/import/<nom>/   → exchange:*
```

Qoidalar: o'chirish/bekor qilish faqat **POST** + CSRF; URL nomlari noyob va `app:name` ko'rinishida; hamma yo'l `{% url %}` orqali.

---

## 6. Konfiguratsiya (`config/settings/`)

| Fayl | Mazmuni |
|---|---|
| `base.py` | `INSTALLED_APPS` (`apps.core`, `apps.students`, …), `TIME_ZONE='Asia/Tashkent'`, `LANGUAGE_CODE='uz'`, `USE_TZ=True`, `LOGGING`, `DEFAULT_AUTO_FIELD` |
| `dev.py` | `DEBUG=True`, SQLite |
| `prod.py` | `DEBUG=False`, `SECRET_KEY` va `ALLOWED_HOSTS` muhitdan, PostgreSQL, `STATIC_ROOT` + whitenoise, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`, HSTS |

---

## 7. Test tuzilmasi

```
apps/<app>/tests/
├── test_models.py        # cheklovlar (CHECK/UNIQUE)
├── test_services.py      # biznes qoidalar — fake repository bilan (DB'siz tez testlar)
├── test_views.py         # HTTP, ruxsatlar, CSRF
└── factories.py          # factory-boy
tests/e2e/                # to'lov → ulush → maosh to'lash to'liq oqimi
```

Majburiy test to'plami (TD.md da batafsil): to'lovni tahrirlash balansni buzmaydi, takroriy to'lov rad etiladi, manfiy summa rad etiladi, ledger yig'indisi = balans, import/eksport aylanishi (round-trip).

---

## 8. Eski ma'lumotni ko'chirish (qisqa reja)

1. Eski `db.sqlite3` zaxira nusxasi.
2. `scripts/migrate_legacy_data.py`:
   - `Guruh.fan` — eski `appone_fan_guruh` dan; bir nechta fan bo'lsa — qo'lda hal qilish ro'yxati.
   - `Guruh.oqituvchi` — eski `Tolov.oqituvchi` dan eng ko'p uchragani; aniq bo'lmasa — qo'lda.
   - `Yozilish` — `apptwo_guruh_oquvchi` dan.
   - `Tolov.davr` — eski `oy` + `sana.year` dan.
   - Ledger: eski to'lovlar bo'yicha `hisoblangan`, eski chiqimlar bo'yicha `tolangan`, farq (hozirgi `maosh` − hisoblangan yig'indi) uchun **bitta `tuzatish` operatsiyasi** (izoh bilan) — buxgalter tasdig'idan keyin.
3. Natijani eski bilan solishtirish hisoboti (soni, jami summalar).
