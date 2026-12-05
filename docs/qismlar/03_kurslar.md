# 3-QISM — Kurslar: Fan, Guruh, Yozilish

**Maqsad:** "kim qaysi guruhda, guruhni kim o'qitadi, qaysi fan, qancha narx" — bazada aniq bog'lanishlar bilan.
**Oldingi qism:** 2-qism (`students`, `teachers`). **Taxminiy vaqt:** 3–4 kun.

## Nima quriladi
```
apps/courses/   models (Fan, Guruh, Yozilish), forms, repositories, services, views, urls, templates/courses/, tests/
```
- `Fan`: `nomi` (unique)
- `Guruh`: nomi (unique), **`fan` FK**, **`oqituvchi` FK**, daraja, `narx` (MoneyField), kutish, faol
- `Yozilish` (through): oquvchi, guruh, boshlangan, tugagan, **chegirma** (%), holat (faol/toxtatilgan/tugagan). `UNIQUE(oquvchi, guruh)` faol uchun.

## Bartaraf etiladigan masalalar (TZ)
| ID | Mazmuni |
|---|---|
| BIZ-05 | O'qituvchi guruhga bog'lanmagan → `Guruh.oqituvchi` |
| BIZ-08 | `Fan.guruh` M2M → `Guruh.fan` FK |
| BIZ-13 | `Yozilish` through modeli (sana, holat, chegirma) |
| BIZ-07 | **Kritik:** guruhga o'quvchi qo'shishda `set()` ko'rinmagan o'quvchilarni o'chiradi. Yangi mantiq: alohida "qo'shish" va "olib tashlash" POST amallari |
| BUG-01 | `redirect('guruh_list')` noto'g'ri nom |
| BUG-08 | O'lik view'lar (`OquvchView`, `TolovView`) |
| BUG-09 | `get_object_or_404` |
| SEC-02 | Guruh o'chirish → POST |
| PERF-01 | `{% if i in guruh.oquvchi.all %}` N+1 → view'da `set` |
| BUG-07 | Takroriy URL nomlari yo'q, `app_name='courses'` |

## Vazifalar
- [x] `Fan`, `Guruh`, `Yozilish` modellari + cheklovlar
- [x] Formalar; guruh ichidagi o'quvchilarni boshqarish sahifasi (qidiruv + paginatsiya bilan, hech kim jimgina o'chib ketmaydi)
- [x] `YozilishService`: qo'shish, to'xtatish, tugatish, chegirma
- [x] CBV'lar (guruh ro'yxati, tafsiloti, qo'shish, tahrir, fanlar CRUD)
- [x] `select_related('fan', 'oqituvchi')`, `prefetch_related`
- [x] Testlar: bir guruh – bir fan, takroriy yozilish rad etiladi, ko'rinmagan o'quvchi yo'qolmaydi

## Qaror va eslatmalar (3-qism bajarilganda)
- **"Olib tashlash" = yozilishni tugatish** (`tugagan`): yozuv o'chirilmaydi, tarix va 4-qismdagi to'lovlar saqlanadi. Alohida **qo'shish** (`oquvchi_qoshish`) va **to'xtatish / davom ettirish / tugatish / chegirma** — hammasi POST.
- **Guruh o'chirilmaydi, arxivlanadi** (`faol`); o'quvchisi bor guruh arxivlanmaydi. Fan o'chiriladi, lekin guruhi bo'lsa — yo'q.
- Ruxsat: fan/guruh yaratish-tahrirlash-arxivlash va **chegirma** — admin; o'quvchini guruhga qo'shish/to'xtatish/chiqarish — admin va kassir; kuzatuvchi faqat ko'radi (`views.py` dagi `STRUCTURE_ROLES`, `ENROLL_ROLES`, `DISCOUNT_ROLES`).
- Qatlamlar: `views` (HTTP) → `forms` → `services` (qoidalar, `interfaces.py` dagi Protocol'larga tayanadi) → `repositories` (ORM) → `models`.

## Eski koddan nima olinadi (`legacy/`)
- `apptwo/models.py` (`Guruh`), `appone/models.py` (`Fan`)
- `apptwo/views.py` (`Guruh*` qismi), `appone/views.py` (`Fan*`)
- `templates/guruh.html`, `guruh_qoshish.html`, `guruh_update.html`, `guruh_oquvchi.html`, `guruh_oquvchi_qoshish.html`, `fanlar.html`, `fan_qoshish.html`, `fan_tahrir.html`

## Qabul mezoni
1. Guruhni yaratishda fan va o'qituvchi majburiy.
2. 399 o'quvchili ro'yxatda ham hech kim guruhdan yo'qolmaydi.
3. Guruh ro'yxati so'rovlar soni o'quvchilar soniga bog'liq emas (N+1 yo'q).
