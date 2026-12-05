from django.db import connection
from django.http import JsonResponse
from django.views import defaults
from django.views.generic import TemplateView

from .permissions import RolePermissionMixin


class HomeView(RolePermissionMixin, TemplateView):
    """Bosh sahifa — kirgan va roli bor foydalanuvchilar uchun."""

    template_name = "core/home.html"


def health(request):
    """Monitoring/Docker uchun: avtorizatsiyasiz, faqat holat (ma'lumot oshkor qilinmaydi)."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:  # noqa: BLE001 — har qanday baza xatosi 503
        return JsonResponse({"status": "db_error"}, status=503)
    return JsonResponse({"status": "ok"})


# Xato sahifalari `templates/errors/` ichida; Django standart `404.html` ni ildizdan
# qidirgani uchun yo'l shu yerda ko'rsatiladi (config/urls.py da ulanadi).
def permission_denied(request, exception=None):
    return defaults.permission_denied(request, exception, template_name="errors/403.html")


def page_not_found(request, exception=None):
    return defaults.page_not_found(request, exception, template_name="errors/404.html")


def server_error(request):
    return defaults.server_error(request, template_name="errors/500.html")
