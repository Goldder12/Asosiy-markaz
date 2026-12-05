from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import FormView, ListView, UpdateView

from apps.core.exceptions import DomainError
from apps.core.pagination import PaginatedSearchMixin
from apps.core.permissions import Role, RolePermissionMixin, has_role

from .forms import OquvchiForm
from .models import Oquvchi
from .repositories import HAMMASI, OquvchiRepository
from .services import OquvchiService

# Ko'rish — barcha rollar; o'zgartirish — administrator va kassir (kuzatuvchi faqat ko'radi).
WRITE_ROLES = (Role.ADMIN, Role.KASSIR)
HOLAT_CHOICES = (
    (Oquvchi.Holat.FAOL, "Faol"),
    (Oquvchi.Holat.ARXIV, "Arxivda"),
    (HAMMASI, "Hammasi"),
)


class OquvchiListView(RolePermissionMixin, PaginatedSearchMixin, ListView):
    """Ro'yxat: butun bazadan qidiruv (?q=), holat (?holat=), paginatsiya (?page=, ?limit=)."""

    template_name = "students/oquvchi_list.html"
    context_object_name = "oquvchilar"

    def get_holat(self) -> str:
        value = self.request.GET.get("holat", Oquvchi.Holat.FAOL)
        return value if value in {choice for choice, _ in HOLAT_CHOICES} else Oquvchi.Holat.FAOL

    def get_queryset(self):
        # Qidiruvni mixin emas, repository bajaradi (ism + familiya birga, telefon — raqamlar).
        repo = OquvchiRepository()
        queryset = repo.filter_by_holat(repo.queryset(), self.get_holat())
        return repo.search(queryset, self.get_search_query())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["holat"] = self.get_holat()
        context["holat_choices"] = HOLAT_CHOICES
        context["can_edit"] = has_role(self.request.user, WRITE_ROLES)
        return context


class OquvchiCreateView(RolePermissionMixin, FormView):
    allowed_roles = WRITE_ROLES
    form_class = OquvchiForm
    template_name = "students/oquvchi_form.html"
    success_url = reverse_lazy("students:list")
    extra_context = {"title": "Yangi o'quvchi"}

    def form_valid(self, form):
        try:
            oquvchi = OquvchiService().create(form.cleaned_data)
        except DomainError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        messages.success(self.request, f"{oquvchi.full_name} qo'shildi.")
        return super().form_valid(form)


class OquvchiUpdateView(RolePermissionMixin, UpdateView):
    allowed_roles = WRITE_ROLES
    form_class = OquvchiForm
    template_name = "students/oquvchi_form.html"
    success_url = reverse_lazy("students:list")

    def get_queryset(self):
        return OquvchiRepository().queryset()  # mavjud bo'lmasa — 404 (BUG-09)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = "O'quvchini tahrirlash"
        return context

    def form_valid(self, form):
        try:
            oquvchi = OquvchiService().update(self.object, form.cleaned_data)
        except DomainError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        messages.success(self.request, f"{oquvchi.full_name} ma'lumotlari saqlandi.")
        return redirect(self.get_success_url())


class _HolatView(RolePermissionMixin, View):
    """Arxivlash/tiklash: faqat POST (+ CSRF) — SEC-02."""

    allowed_roles = WRITE_ROLES
    http_method_names = ["post"]
    success_message = ""

    def perform(self, service: OquvchiService, oquvchi: Oquvchi) -> None:
        raise NotImplementedError

    def post(self, request, pk):
        oquvchi = get_object_or_404(OquvchiRepository().queryset(), pk=pk)
        try:
            self.perform(OquvchiService(), oquvchi)
        except DomainError as exc:
            messages.warning(request, str(exc))
        else:
            messages.success(request, self.success_message.format(nom=oquvchi.full_name))
        return redirect("students:list")


class OquvchiArchiveView(_HolatView):
    success_message = "{nom} arxivga o'tkazildi."

    def perform(self, service, oquvchi):
        service.archive(oquvchi)


class OquvchiRestoreView(_HolatView):
    success_message = "{nom} arxivdan qaytarildi."

    def perform(self, service, oquvchi):
        service.restore(oquvchi)
