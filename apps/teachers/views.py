from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import FormView, ListView, UpdateView

from apps.core.exceptions import DomainError
from apps.core.pagination import PaginatedSearchMixin
from apps.core.permissions import Role, RolePermissionMixin, has_role

from .forms import OqituvchiForm
from .models import Oqituvchi
from .repositories import ARXIV, FAOL, HAMMASI, OqituvchiRepository
from .services import OqituvchiService

# Ko'rish — barcha rollar; o'zgartirish (foiz — pul masalasi) — faqat administrator.
WRITE_ROLES = (Role.ADMIN,)
HOLAT_CHOICES = ((FAOL, "Faol"), (ARXIV, "Arxivda"), (HAMMASI, "Hammasi"))


class OqituvchiListView(RolePermissionMixin, PaginatedSearchMixin, ListView):
    """Ro'yxat: butun bazadan qidiruv (?q=), holat (?holat=), paginatsiya (?page=, ?limit=)."""

    template_name = "teachers/oqituvchi_list.html"
    context_object_name = "oqituvchilar"

    def get_holat(self) -> str:
        value = self.request.GET.get("holat", FAOL)
        return value if value in {choice for choice, _ in HOLAT_CHOICES} else FAOL

    def get_queryset(self):
        repo = OqituvchiRepository()
        queryset = repo.filter_by_holat(repo.queryset(), self.get_holat())
        return repo.search(queryset, self.get_search_query())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["holat"] = self.get_holat()
        context["holat_choices"] = HOLAT_CHOICES
        context["can_edit"] = has_role(self.request.user, WRITE_ROLES)
        return context


class OqituvchiCreateView(RolePermissionMixin, FormView):
    allowed_roles = WRITE_ROLES
    form_class = OqituvchiForm
    template_name = "teachers/oqituvchi_form.html"
    success_url = reverse_lazy("teachers:list")
    extra_context = {"title": "Yangi o'qituvchi"}

    def form_valid(self, form):
        try:
            oqituvchi = OqituvchiService().create(form.cleaned_data)
        except DomainError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        messages.success(self.request, f"{oqituvchi.ism} qo'shildi.")
        return super().form_valid(form)


class OqituvchiUpdateView(RolePermissionMixin, UpdateView):
    allowed_roles = WRITE_ROLES
    form_class = OqituvchiForm
    template_name = "teachers/oqituvchi_form.html"
    success_url = reverse_lazy("teachers:list")

    def get_queryset(self):
        return OqituvchiRepository().queryset()  # mavjud bo'lmasa — 404 (BUG-09)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = "O'qituvchini tahrirlash"
        return context

    def form_valid(self, form):
        try:
            oqituvchi = OqituvchiService().update(self.object, form.cleaned_data)
        except DomainError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        messages.success(self.request, f"{oqituvchi.ism} ma'lumotlari saqlandi.")
        return redirect(self.get_success_url())


class _HolatView(RolePermissionMixin, View):
    """Arxivlash/tiklash: faqat POST (+ CSRF) — SEC-02."""

    allowed_roles = WRITE_ROLES
    http_method_names = ["post"]
    success_message = ""

    def perform(self, service: OqituvchiService, oqituvchi: Oqituvchi) -> None:
        raise NotImplementedError

    def post(self, request, pk):
        oqituvchi = get_object_or_404(OqituvchiRepository().queryset(), pk=pk)
        try:
            self.perform(OqituvchiService(), oqituvchi)
        except DomainError as exc:
            messages.warning(request, str(exc))
        else:
            messages.success(request, self.success_message.format(nom=oqituvchi.ism))
        return redirect("teachers:list")


class OqituvchiArchiveView(_HolatView):
    success_message = "{nom} arxivga o'tkazildi."

    def perform(self, service, oqituvchi):
        service.archive(oqituvchi)


class OqituvchiRestoreView(_HolatView):
    success_message = "{nom} arxivdan qaytarildi."

    def perform(self, service, oqituvchi):
        service.restore(oqituvchi)
