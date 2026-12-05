"""HTTP: ruxsatlar (SEC-03), content-type (BUG-12), yuklash xatolari 500 bermaydi (BUG-05),
oldindan ko'rish → tasdiqlash oqimi, noyob URL nomlari (BUG-07)."""

import tempfile
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from openpyxl import load_workbook
from django.urls import get_resolver, reverse

from apps.core.permissions import Role
from apps.core.testing import make_user
from apps.courses.tests.factories import make_guruh, make_oquvchi, make_yozilish
from apps.exchange import registry
from apps.exchange.exporters.xlsx import XLSX_CONTENT_TYPE
from apps.students.models import Oquvchi

from .helpers import csv_bytes

HEAD = "Ism,Familiya,Telefon,Maktab"


def upload(data: bytes, name="a.csv"):
    return {"file": SimpleUploadedFile(name, data)}


class ExchangeViewBase(TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.settings_override = override_settings(EXCHANGE_TMP_DIR=Path(self._tmp.name))
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.admin = make_user("admin", Role.ADMIN)
        self.kassir = make_user("kassir", Role.KASSIR)
        self.kuzatuvchi = make_user("kuzatuvchi", Role.KUZATUVCHI)
        self.client.force_login(self.admin)


class AccessTests(ExchangeViewBase):
    def test_kirmagan_loginga_yuboriladi(self):
        self.client.logout()
        for url in (
            reverse("exchange:index"),
            reverse("exchange:export", args=["oquvchi"]),
            reverse("exchange:import", args=["oquvchi"]),
        ):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn("next=", response["Location"])

    def test_kuzatuvchi_hech_narsa_ola_olmaydi(self):
        self.client.force_login(self.kuzatuvchi)
        urls = [reverse("exchange:index")]
        for nom in ("oquvchi", "tolov", "maosh", "guruh"):
            urls.append(reverse("exchange:export", args=[nom]))
        urls += [reverse("exchange:import", args=[n]) for n in ("oquvchi", "oqituvchi", "guruh")]
        urls += [reverse("exchange:template", args=["oquvchi"])]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_kassir_oqituvchi_va_guruh_importini_qila_olmaydi(self):
        self.client.force_login(self.kassir)
        for nom, kod in (("oqituvchi", 403), ("guruh", 403), ("oquvchi", 200)):
            url = reverse("exchange:import", args=[nom])
            self.assertEqual(self.client.get(url).status_code, kod)
        url = reverse("exchange:export", args=["oqituvchi"])
        self.assertEqual(self.client.get(url).status_code, 403)
        url = reverse("exchange:export", args=["tolov"])
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_noma_lum_tur_404(self):
        self.assertEqual(self.client.get(reverse("exchange:export", args=["yoq"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("exchange:import", args=["yoq"])).status_code, 404)

    def test_index_faqat_ruxsat_berilganlarni_korsatadi(self):
        self.client.force_login(self.kassir)
        html = self.client.get(reverse("exchange:index")).content.decode()
        self.assertIn(reverse("exchange:export", args=["tolov"]), html)
        self.assertNotIn(reverse("exchange:export", args=["oqituvchi"]), html)

    def test_url_nomlari_noyob(self):  # BUG-07
        for namespace in ("exchange", "reports"):
            resolver = get_resolver().namespace_dict[namespace][1]
            names = [pattern.name for pattern in resolver.url_patterns]
            self.assertEqual(len(names), len(set(names)), namespace)


class ExportViewTests(ExchangeViewBase):
    def test_xlsx_content_type_va_fayl_nomi(self):  # BUG-12
        make_guruh("Mat-1")
        response = self.client.get(reverse("exchange:export", args=["guruh"]))
        self.assertEqual(response["Content-Type"], XLSX_CONTENT_TYPE)
        self.assertIn('attachment; filename="guruhlar-', response["Content-Disposition"])
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertTrue(response.content.startswith(b"PK"))

    def test_csv_format(self):
        make_guruh("Mat-1")
        response = self.client.get(reverse("exchange:export", args=["guruh"]), {"format": "csv"})
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertTrue(response.content.startswith("\ufeffNomi".encode()))

    def test_notogri_filtr_va_format_500_bermaydi(self):
        for params in ({"dan": "xato"}, {"format": "pdf"}, {"davr": "2026-13"}):
            response = self.client.get(reverse("exchange:export", args=["tolov"]), params)
            self.assertRedirects(response, reverse("exchange:index"), fetch_redirect_response=False)

    def test_eksport_post_qabul_qilmaydi(self):
        url = reverse("exchange:export", args=["guruh"])
        self.assertEqual(self.client.post(url).status_code, 405)


class ImportFlowTests(ExchangeViewBase):
    def url(self, name, nom="oquvchi"):
        return reverse(f"exchange:{name}", args=[nom])

    def test_fayl_yoq_500_emas(self):  # BUG-05
        response = self.client.post(self.url("import"), {})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fayl tanlanmagan")

    def test_notogri_fayl_turi_va_buzuq_fayl(self):
        for name, data in (("a.exe", b"MZ"), ("a.xlsx", b"not a zip"), ("a.csv", b"")):
            response = self.client.post(self.url("import"), upload(data, name))
            self.assertEqual(response.status_code, 200, name)
            self.assertEqual(Oquvchi.objects.count(), 0)

    def test_oldindan_korish_yozmaydi_tasdiq_yozadi(self):
        data = csv_bytes(HEAD, "Ali,Valiyev,+998901112233,5-maktab")
        preview = self.client.post(self.url("import"), upload(data))
        self.assertContains(preview, "Tasdiqlash va saqlash")
        self.assertEqual(Oquvchi.objects.count(), 0)  # dry-run

        token = preview.context["token"]
        response = self.client.post(self.url("import_confirm"), {"token": token})
        self.assertRedirects(response, reverse("students:list"))
        self.assertEqual(Oquvchi.objects.get().ism, "Ali")

        again = self.client.post(self.url("import_confirm"), {"token": token})  # bir martalik
        self.assertRedirects(again, self.url("import"), fetch_redirect_response=False)
        self.assertEqual(Oquvchi.objects.count(), 1)

    def test_xatolar_qator_raqami_bilan_korsatiladi(self):
        data = csv_bytes(HEAD, "Ali,Valiyev,+998901112233,5", "Vali,,+998901112234,5")
        response = self.client.post(self.url("import"), upload(data))
        self.assertContains(response, "Hech narsa saqlanmadi")
        self.assertEqual(response.context["token"], "")
        self.assertEqual([e.row for e in response.context["report"].errors], [3])
        self.assertEqual(Oquvchi.objects.count(), 0)

    def test_tasdiq_boshqa_foydalanuvchi_tokeni_bilan_ishlamaydi(self):
        data = csv_bytes(HEAD, "Ali,Valiyev,+998901112233,5")
        token = self.client.post(self.url("import"), upload(data)).context["token"]
        self.client.force_login(self.kassir)
        self.client.post(self.url("import_confirm"), {"token": token})
        self.assertEqual(Oquvchi.objects.count(), 0)

    def test_tasdiq_notogri_token(self):
        for token in ("", "../../etc/passwd", "0" * 32):
            self.client.post(self.url("import_confirm"), {"token": token})
        self.assertEqual(Oquvchi.objects.count(), 0)

    def test_tasdiq_faqat_post(self):
        self.assertEqual(self.client.get(self.url("import_confirm")).status_code, 405)

    def test_tasdiq_vaqtida_malumot_ozgarsa_yozilmaydi(self):
        data = csv_bytes(HEAD, "Ali,Valiyev,+998901112233,5")
        token = self.client.post(self.url("import"), upload(data)).context["token"]
        Oquvchi.objects.create(ism="Ali", familiya="Valiyev", maktab="1", telefon="+998901112233")
        Oquvchi.objects.create(ism="Ali", familiya="Valiyev", maktab="2", telefon="+998901112233")
        response = self.client.post(self.url("import_confirm"), {"token": token})
        self.assertContains(response, "Hech narsa saqlanmadi")  # ikki xil mos o'quvchi

    def test_shablon_yuklanadi_va_importga_mos(self):
        for nom in ("oquvchi", "oqituvchi", "guruh"):
            response = self.client.get(self.url("template", nom))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], XLSX_CONTENT_TYPE)

    def test_shablon_fayli_importer_ustunlariga_mos(self):
        """Shablon va importer ajralib ketmasin (eski `oylik_tulov`/`maosh` ustunlari yo'q)."""
        for nom, cls in registry.importers.items():
            path = Path(settings.MEDIA_ROOT) / "import_templates" / cls.template_filename
            sheet = load_workbook(path).active
            headers = [cell.value for cell in sheet[1]]
            self.assertEqual(headers, [c.header for c in cls.columns], nom)

    def test_rol_kassir_oquvchi_import_qila_oladi(self):
        self.client.force_login(self.kassir)
        data = csv_bytes(HEAD, "Ali,Valiyev,+998901112233,5")
        token = self.client.post(self.url("import"), upload(data)).context["token"]
        self.client.post(self.url("import_confirm"), {"token": token})
        self.assertEqual(Oquvchi.objects.count(), 1)

    def test_import_yozilishlarga_tegmaydi(self):
        guruh = make_guruh("Mat-1")
        oquvchi = make_oquvchi("Ali", "Valiyev")
        make_yozilish(guruh, oquvchi)
        data = csv_bytes(HEAD, f"Ali,Valiyev,{oquvchi.telefon},Yangi")
        token = self.client.post(self.url("import"), upload(data)).context["token"]
        self.client.post(self.url("import_confirm"), {"token": token})
        self.assertEqual(guruh.yozilishlar.count(), 1)
