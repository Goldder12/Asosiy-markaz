"""Qabul mezoni 3: yangi eksport turi mavjud fayllarni o'zgartirmasdan qo'shiladi (OCP)."""

import io

from django.test import TestCase
from django.urls import reverse

from apps.core.permissions import Role
from apps.core.testing import make_user
from apps.courses.tests.factories import make_guruh
from apps.exchange import registry
from apps.exchange.exporters.base import TabularExporter
from apps.exchange.exporters.datasets import BaseDataset
from apps.exchange.reading import read_table


class RegistryTests(TestCase):
    def test_standart_turlar_royxatda(self):
        for nom in ("oquvchi", "oqituvchi", "guruh", "tolov", "bugun", "statistika", "maosh"):
            self.assertIsNotNone(registry.datasets.get(nom), nom)
        self.assertEqual(set(registry.formats.names()), {"csv", "xlsx"})
        self.assertEqual(set(registry.importers.names()), {"guruh", "oqituvchi", "oquvchi"})

    def test_yangi_dataset_va_format_faqat_yangi_klass(self):
        @registry.register_dataset("sinov_dataset")
        class SinovDataset(BaseDataset):
            title = "Sinov"
            headers = ["A", "B"]
            stem = "sinov"
            allowed_roles = (Role.ADMIN,)

            def rows(self):
                return [(1, "=2+2")]

        @registry.register_format("tsv")
        class TsvExporter(TabularExporter):
            content_type = "text/tab-separated-values"
            extension = "tsv"
            label = "TSV"

            def write_table(self, out, *, title, headers, rows):
                lines = ["\t".join(map(str, headers))] + ["\t".join(map(str, r)) for r in rows]
                out.write("\n".join(lines).encode())

        self.addCleanup(registry.datasets._items.pop, "sinov_dataset")
        self.addCleanup(registry.formats._items.pop, "tsv")

        buffer = io.BytesIO()
        TsvExporter(SinovDataset()).write(buffer)
        self.assertEqual(buffer.getvalue().decode(), "A\tB\n1\t'=2+2")  # sanitizatsiya baza klassda

        self.client.force_login(make_user("admin", Role.ADMIN))
        url = reverse("exchange:export", args=["sinov_dataset"])
        response = self.client.get(url, {"format": "tsv"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/tab-separated-values")

    def test_xlsx_va_csv_almashinadi(self):
        make_guruh("Mat-1")
        dataset_cls = registry.datasets.get("guruh")
        for nom in ("xlsx", "csv"):
            exporter = registry.formats.get(nom)(dataset_cls())
            buffer = io.BytesIO()
            exporter.write(buffer)
            buffer.seek(0)
            self.assertTrue(exporter.filename.endswith(f".{nom}"))
            table = read_table(buffer, exporter.filename)
            self.assertEqual(table.rows[0].cells[0], "Mat-1")
