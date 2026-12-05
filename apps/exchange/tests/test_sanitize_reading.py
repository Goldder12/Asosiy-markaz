"""Formula-injection (SEC-08), xavfsiz o'qish (BUG-05), ustun nomlari (BUG-04) — DB'siz testlar."""

import io
import zipfile
from decimal import Decimal

from django.test import SimpleTestCase
from openpyxl import Workbook

from apps.exchange.columns import normalize_header
from apps.exchange.reading import Limits, UploadError, cell_to_text, read_table
from apps.exchange.sanitize import FormulaCellError, clean_imported_text, sanitize_cell

LIMITS = Limits(max_bytes=10_000, max_rows=5, max_columns=5)


def xlsx_bytes(rows) -> bytes:
    workbook = Workbook()
    for row in rows:
        workbook.active.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


class FormulaInjectionTests(SimpleTestCase):
    def test_xavfli_boshlanishlar_belgilanadi(self):
        for value in ("=1+1", "+cmd|' /C calc'!A0", "-2+3x", "@SUM(A1)", "\t=1"):
            self.assertEqual(sanitize_cell(value), "'" + value)

    def test_oddiy_qiymatlar_ozgarmaydi(self):
        for value in ("Ali", "+998 90 123-45-67", "-5", 250000, Decimal("40.00"), None):
            self.assertEqual(sanitize_cell(value), value)

    def test_import_belgisiz_formulani_rad_etadi(self):
        for value in ("=1+1", "@x", "+abc", "-"):
            with self.assertRaises(FormulaCellError):
                clean_imported_text(value)

    def test_eksport_belgilagan_qiymat_matn_sifatida_qaytadi(self):
        self.assertEqual(clean_imported_text("'=1+1"), "=1+1")
        self.assertEqual(clean_imported_text(sanitize_cell("-1-uy")), "-1-uy")


class ReadTableTests(SimpleTestCase):
    def test_xlsx_bosh_katak_nan_emas_va_son_matnga(self):
        data = xlsx_bytes([["Ism", "Telefon"], ["Ali", 901234567.0], [None, None], ["Vali", None]])
        table = read_table(io.BytesIO(data), "a.xlsx", LIMITS)
        self.assertEqual(table.headers, ("Ism", "Telefon"))
        self.assertEqual([r.cells for r in table.rows], [("Ali", "901234567"), ("Vali", "")])
        self.assertEqual([r.number for r in table.rows], [2, 4])  # bo'sh qator o'tkazildi

    def test_formula_hisoblanmaydi(self):
        data = xlsx_bytes([["Ism"], ["=1+1"]])  # openpyxl uni formula sifatida yozadi
        with self.assertRaises(UploadError):  # keshlangan qiymat yo'q → qator bo'sh
            read_table(io.BytesIO(data), "a.xlsx", LIMITS)

    def test_csv_nuqtali_vergul_va_bom(self):
        raw = "\ufeffIsm;Familiya\nAli;Valiyev\n".encode()
        table = read_table(io.BytesIO(raw), "a.CSV", LIMITS)
        self.assertEqual(table.headers, ("Ism", "Familiya"))
        self.assertEqual(table.rows[0].cells, ("Ali", "Valiyev"))

    def test_rad_etiladi(self):
        cases = {
            "kengaytma": (b"x", "a.xls"),
            "bo'sh": (b"", "a.csv"),
            "zip emas": (b"hello", "a.xlsx"),
            "katta": (b"a,b\n" + b"1,2\n" * 5000, "a.csv"),
            "ko'p qator": (b"a,b\n" + b"1,2\n" * 10, "a.csv"),
            "ko'p ustun": (b"a,b,c,d,e,f\n1,2,3,4,5,6\n", "a.csv"),
            "faqat sarlavha": (b"a,b\n", "a.csv"),
        }
        for name, (data, filename) in cases.items():
            with self.subTest(name), self.assertRaises(UploadError):
                read_table(io.BytesIO(data), filename, LIMITS)

    def test_zip_bomba(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", "<x/>")
            archive.writestr("xl/worksheets/sheet1.xml", "0" * 200_000)
        with self.assertRaises(UploadError):
            limits = Limits(max_bytes=10_000, max_unpacked_bytes=1000)
            read_table(io.BytesIO(buffer.getvalue()), "a.xlsx", limits)

    def test_cell_to_text(self):
        self.assertEqual(cell_to_text(None), "")
        self.assertEqual(cell_to_text(float("nan")), "")
        self.assertEqual(cell_to_text(7.0), "7")
        self.assertEqual(cell_to_text(40.5), "40.5")
        self.assertEqual(cell_to_text(Decimal("40.00")), "40.00")


class HeaderTests(SimpleTestCase):
    def test_nomlar_bir_xil_normallashadi(self):
        self.assertEqual(normalize_header("Ota-onasi"), normalize_header("ota_onasi"))
        self.assertEqual(normalize_header("O'qituvchi"), normalize_header("O‘qituvchi"))
