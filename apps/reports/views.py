"""Hisobot view'lari — faqat HTTP: filtr → dashboard → javob. ORM yo'q (ARC-05)."""

from urllib.parse import urlencode

from django.contrib.staticfiles import finders
from django.http import JsonResponse
from django.urls import reverse
from django.utils.functional import cached_property
from django.views import View
from django.views.generic import TemplateView

from apps.core.clock import SystemClock
from apps.core.permissions import RolePermissionMixin

from .dashboard import DashboardBuilder
from .forms import ReportFilterForm
from .permissions import REPORT_ROLES

CHARTJS_STATIC_PATH = "vendor/chartjs/chart.umd.min.js"


class _ReportMixin(RolePermissionMixin):
    allowed_roles = REPORT_ROLES

    @cached_property
    def filter_form(self) -> ReportFilterForm:
        form = ReportFilterForm(self.request.GET)
        form.is_valid()
        return form

    @cached_property
    def date_range(self):
        return self.filter_form.resolved_range(SystemClock().today())

    def build_dashboard(self):
        dan, gacha = self.date_range
        return DashboardBuilder().build(dan, gacha)


class DashboardView(_ReportMixin, TemplateView):
    template_name = "reports/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        dashboard = self.build_dashboard()
        dan, gacha = self.date_range
        query = urlencode(
            {"dan": f"{dan.yil:04d}-{dan.oy:02d}", "gacha": f"{gacha.yil:04d}-{gacha.oy:02d}"}
        )
        context.update(
            filter_form=self.filter_form,
            d=dashboard,
            dan=dan,
            gacha=gacha,
            data_url=f"{reverse('reports:data')}?{query}",
            export_query=query,
            has_chartjs=finders.find(CHARTJS_STATIC_PATH) is not None,
            chartjs_path=CHARTJS_STATIC_PATH,
        )
        return context


class DataJsonView(_ReportMixin, View):
    """Diagramma uchun JSON. Pul ma'lumoti — keshlanmaydi."""

    http_method_names = ["get"]

    def get(self, request):
        response = JsonResponse(self.build_dashboard().chart_data())
        response["Cache-Control"] = "private, no-store"
        return response
