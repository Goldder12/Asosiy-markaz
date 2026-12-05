"""Exchange testlari uchun yordamchilar (test_*.py emas)."""

import io

from apps.exchange import registry
from apps.exchange.reading import read_table


def export_bytes(dataset_name: str, fmt: str = "xlsx", **filters) -> tuple[bytes, str]:
    dataset = registry.datasets.get(dataset_name)(filters=filters)
    exporter = registry.formats.get(fmt)(dataset)
    buffer = io.BytesIO()
    exporter.write(buffer)
    return buffer.getvalue(), exporter.filename


def export_table(dataset_name: str, fmt: str = "xlsx", **filters):
    data, filename = export_bytes(dataset_name, fmt, **filters)
    return read_table(io.BytesIO(data), filename)


def run_import(importer_name: str, data: bytes, filename: str, *, dry_run=False):
    table = read_table(io.BytesIO(data), filename)
    return registry.importers.get(importer_name)().run(table, dry_run=dry_run)


def csv_bytes(*lines: str) -> bytes:
    return ("\ufeff" + "\n".join(lines) + "\n").encode("utf-8")
