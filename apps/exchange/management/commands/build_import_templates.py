"""`python manage.py build_import_templates` — `media/import_templates/*.xlsx` ni importer
ustunlaridan qayta yaratadi (ustun o'zgarsa, shablon ham avtomatik moslashadi)."""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.exchange import registry
from apps.exchange.shablon import build_template


class Command(BaseCommand):
    help = "Import shablonlarini (.xlsx) importer ustunlaridan yaratadi."

    def handle(self, *args, **options):
        directory = Path(settings.MEDIA_ROOT) / "import_templates"
        directory.mkdir(parents=True, exist_ok=True)
        for _, importer_cls in registry.importers.items():
            path = directory / importer_cls.template_filename
            path.write_bytes(build_template(importer_cls.columns, importer_cls.title))
            self.stdout.write(self.style.SUCCESS(f"{path.name} yaratildi"))
