"""Asosiy URL konfiguratsiyasi — faqat include(...)."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.accounts.urls")),
    path("oquvchilar/", include("apps.students.urls")),
    path("oqituvchilar/", include("apps.teachers.urls")),
    path("", include("apps.courses.urls")),  # /fanlar/, /guruhlar/
    path("", include("apps.billing.urls")),  # /tolovlar/, /maosh/
    path("", include("apps.reports.urls")),  # /hisobotlar/
    path("", include("apps.exchange.urls")),  # /almashinuv/
    path("", include("apps.core.urls")),
]

handler403 = "apps.core.views.permission_denied"
handler404 = "apps.core.views.page_not_found"
handler500 = "apps.core.views.server_error"
