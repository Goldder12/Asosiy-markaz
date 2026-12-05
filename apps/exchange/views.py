"""Import/eksport view'lari — faqat HTTP (ARC-05). Hech qanday ORM, openpyxl, csv yo'q:
view `registry` dan klassni oladi va interfeys orqali chaqiradi (yangi tur = yangi klass)."""

import io
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views import View

from apps.core.exceptions import DomainError
from apps.core.permissions import RolePermissionMixin, has_role

from . import registry
from .forms import FILTERS, ExportFilterForm, UploadForm
from .pending import PendingUploads
from .reading import UploadError, read_table
from .shablon import build_template

XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
DEFAULT_FORMAT = "xlsx"


def _private(response):
    """Shaxsiy/moliyaviy fayllar keshlanmaydi va brauzer turini taxmin qilmaydi."""
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def _get_or_404(registry_, nom: str, user):
    cls = registry_.get(nom)
    if cls is None:
        raise Http404("Bunday tur mavjud emas.")
    if not has_role(user, cls.allowed_roles):
        raise PermissionDenied("Bu amal uchun sizda ruxsat yo'q.")
    return cls


class IndexView(RolePermissionMixin, View):
    """Foydalanuvchi ruxsati bor eksport va import turlari."""

    def get(self, request):
        exports = [
            {
                "nom": nom,
                "title": cls.title,
                "description": cls.description,
                "filters": [(name, *FILTERS[name]) for name in cls.filter_fields],
            }
            for nom, cls in registry.datasets.items()
            if has_role(request.user, cls.allowed_roles)
        ]
        imports = [
            {"nom": nom, "title": cls.title}
            for nom, cls in registry.importers.items()
            if has_role(request.user, cls.allowed_roles)
        ]
        if not exports and not imports:
            raise PermissionDenied("Bu sahifaga kirish uchun sizda ruxsat yo'q.")
        formats = [(nom, cls.label) for nom, cls in registry.formats.items()]
        context = {"exports": exports, "imports": imports, "formats": formats}
        return render(request, "exchange/index.html", context)


class ExportView(RolePermissionMixin, View):
    http_method_names = ["get"]

    def get(self, request, nom):
        dataset_cls = _get_or_404(registry.datasets, nom, request.user)
        form = ExportFilterForm(request.GET)
        if not form.is_valid():
            for errors in form.errors.values():
                messages.error(request, "; ".join(errors))
            return redirect("exchange:index")
        data = form.cleaned_data
        format_cls = registry.formats.get(data.get("format") or DEFAULT_FORMAT)
        if format_cls is None:
            messages.error(request, "Noma'lum fayl formati.")
            return redirect("exchange:index")

        filters = {k: v for k, v in data.items() if k in dataset_cls.filter_fields and v}
        exporter = format_cls(dataset_cls(filters=filters))
        buffer = io.BytesIO()
        exporter.write(buffer)
        response = HttpResponse(buffer.getvalue(), content_type=exporter.content_type)
        response["Content-Disposition"] = f'attachment; filename="{exporter.filename}"'
        return _private(response)


class TemplateDownloadView(RolePermissionMixin, View):
    """Import shabloni: `media/import_templates/` dagi fayl; bo'lmasa ustunlardan yasaladi."""

    http_method_names = ["get"]

    def get(self, request, nom):
        importer_cls = _get_or_404(registry.importers, nom, request.user)
        path = Path(settings.MEDIA_ROOT) / "import_templates" / importer_cls.template_filename
        if path.is_file():
            response = FileResponse(
                path.open("rb"),
                as_attachment=True,
                filename=importer_cls.template_filename,
                content_type=XLSX_CONTENT_TYPE,
            )
        else:
            response = HttpResponse(
                build_template(importer_cls.columns, importer_cls.title),
                content_type=XLSX_CONTENT_TYPE,
            )
            response["Content-Disposition"] = (
                f'attachment; filename="{importer_cls.template_filename}"'
            )
        return _private(response)


class ImportView(RolePermissionMixin, View):
    """1-qadam: fayl yuklash → tekshirish va OLDINDAN KO'RISH (hech narsa yozilmaydi)."""

    http_method_names = ["get", "post"]

    def _render_form(self, request, importer_cls, form):
        context = {
            "importer": importer_cls,
            "form": form,
            "columns": importer_cls.columns,
            "nom": importer_cls.name,
        }
        return render(request, "exchange/import_form.html", context)

    def get(self, request, nom):
        importer_cls = _get_or_404(registry.importers, nom, request.user)
        return self._render_form(request, importer_cls, UploadForm())

    def post(self, request, nom):
        importer_cls = _get_or_404(registry.importers, nom, request.user)
        form = UploadForm(request.POST, request.FILES)
        if not form.is_valid():
            return self._render_form(request, importer_cls, form)

        upload = form.cleaned_data["file"]
        try:
            table = read_table(upload, upload.name)
        except UploadError as exc:
            form.add_error("file", str(exc))
            return self._render_form(request, importer_cls, form)

        report = importer_cls().run(table, dry_run=True)
        token = ""
        if report.ok:
            upload.seek(0)
            token = PendingUploads().save(
                user_id=request.user.pk,
                importer=importer_cls.name,
                filename=upload.name,
                data=upload.read(),
            )
        return render(
            request,
            "exchange/import_preview.html",
            {"importer": importer_cls, "report": report, "token": token, "filename": upload.name},
        )


class ImportConfirmView(RolePermissionMixin, View):
    """2-qadam: tasdiqlash. Fayl QAYTA tekshiriladi va bitta tranzaksiyada yoziladi."""

    http_method_names = ["post"]

    def post(self, request, nom):
        importer_cls = _get_or_404(registry.importers, nom, request.user)
        retry_url = reverse("exchange:import", args=[importer_cls.name])
        pending = PendingUploads()
        token = request.POST.get("token", "")
        stored = pending.load(token, user_id=request.user.pk, importer=importer_cls.name)
        if stored is None:
            messages.error(
                request, "Yuklangan fayl topilmadi yoki muddati tugagan. Faylni qaytadan yuklang."
            )
            return redirect(retry_url)
        filename, data = stored
        pending.delete(token)  # bir martalik

        try:
            table = read_table(io.BytesIO(data), filename)
            report = importer_cls().run(table, dry_run=False)
        except DomainError as exc:  # UploadError, ImportConflict
            messages.error(request, str(exc))
            return redirect(retry_url)

        if not report.ok:  # oldindan ko'rishdan keyin ma'lumot o'zgargan bo'lishi mumkin
            return render(
                request,
                "exchange/import_preview.html",
                {"importer": importer_cls, "report": report, "token": "", "filename": filename},
            )
        messages.success(
            request,
            f"Import bajarildi: {report.created} ta yangi, {report.updated} ta yangilandi, "
            f"{report.unchanged} ta o'zgarmadi.",
        )
        return redirect(importer_cls.success_url_name)
