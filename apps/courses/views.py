from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.functional import cached_property
from django.views import View
from django.views.generic import FormView, ListView, UpdateView

from apps.core.exceptions import DomainError
from apps.core.pagination import PaginatedSearchMixin
from apps.core.permissions import Role, RolePermissionMixin, has_role
from apps.students.models import Oquvchi
from apps.students.repositories import OquvchiRepository

from .forms import ChegirmaForm, FanForm, GuruhForm
from .models import Yozilish
from .repositories import (
    ARXIV,
    FAOL,
    HAMMASI,
    FanRepository,
    GuruhRepository,
    YozilishRepository,
)
from .services import FanService, GuruhService, YozilishService

# Ko'rish — barcha rollar. Tuzilma (fan, guruh) va chegirma — pul masalasi, faqat administrator;
# o'quvchini guruhga qo'shish/to'xtatish/chiqarish — administrator va kassir.
STRUCTURE_ROLES = (Role.ADMIN,)
ENROLL_ROLES = (Role.ADMIN, Role.KASSIR)
DISCOUNT_ROLES = (Role.ADMIN,)

GURUH_HOLAT_CHOICES = ((FAOL, "Faol"), (ARXIV, "Arxivda"), (HAMMASI, "Hammasi"))
YOZILISH_HOLAT_CHOICES = (*Yozilish.Holat.choices, (HAMMASI, "Hammasi"))

MAX_DB_ID = 2**63 - 1


def parse_ids(values) -> list[int]:
    """Formadan kelgan id'lar: yaroqsizlari jimgina tashlanadi (500 emas)."""
    ids = []
    for value in values:
        try:
            number = int(value)
        except (TypeError, ValueError):
            continue
        if 0 < number <= MAX_DB_ID:
            ids.append(number)
    return ids


# --- Umumiy mixin va bazaviy view'lar --------------------------------------------------------
class HolatFilterMixin:
    """`?holat=` filtri: yaroqsiz qiymat standartga tushadi. `PaginatedSearchMixin` dan oldin."""

    holat_choices: tuple = ()
    holat_default = FAOL

    def get_holat(self) -> str:
        value = self.request.GET.get("holat", self.holat_default)
        allowed = {choice for choice, _ in self.holat_choices}
        return value if value in allowed else self.holat_default

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["holat"] = self.get_holat()
        context["holat_choices"] = self.holat_choices
        return context


class GuruhMixin:
    """URL'dagi `pk` bo'yicha guruhni bir marta oladi (mavjud bo'lmasa — 404, BUG-09)."""

    @cached_property
    def guruh(self):
        return get_object_or_404(GuruhRepository().queryset(), pk=self.kwargs["pk"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["guruh"] = self.guruh
        return context


class FormPageMixin:
    """Bitta `courses/form.html` shabloni uchun sarlavha va bekor qilish manzili."""

    template_name = "courses/form.html"
    title = ""
    cancel_url = None

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = self.title
        context["cancel_url"] = self.cancel_url
        return context


class _ObjectActionView(RolePermissionMixin, View):
    """Obyekt ustidagi amal: faqat POST (+ CSRF) — SEC-02. Qoida buzilsa xabar, 500 emas."""

    http_method_names = ["post"]
    success_message = ""

    def get_object(self, **kwargs):
        raise NotImplementedError

    def perform(self, obj) -> None:
        raise NotImplementedError

    def get_success_url(self, obj) -> str:
        raise NotImplementedError

    def describe(self, obj) -> str:
        return str(obj)

    def post(self, request, **kwargs):
        obj = self.get_object(**kwargs)
        try:
            self.perform(obj)
        except DomainError as exc:
            messages.warning(request, str(exc))
        else:
            messages.success(request, self.success_message.format(nom=self.describe(obj)))
        return redirect(self.get_success_url(obj))


# --- Fanlar ---------------------------------------------------------------------------------
class FanListView(RolePermissionMixin, PaginatedSearchMixin, ListView):
    template_name = "courses/fan_list.html"
    context_object_name = "fanlar"

    def get_queryset(self):
        repo = FanRepository()
        return repo.search(repo.queryset(), self.get_search_query())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_edit"] = has_role(self.request.user, STRUCTURE_ROLES)
        return context


class FanCreateView(FormPageMixin, RolePermissionMixin, FormView):
    allowed_roles = STRUCTURE_ROLES
    form_class = FanForm
    success_url = reverse_lazy("courses:fan_list")
    title = "Yangi fan"
    cancel_url = reverse_lazy("courses:fan_list")

    def form_valid(self, form):
        try:
            fan = FanService().create(form.cleaned_data)
        except DomainError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        messages.success(self.request, f"«{fan.nomi}» fani qo'shildi.")
        return super().form_valid(form)


class FanUpdateView(FormPageMixin, RolePermissionMixin, UpdateView):
    allowed_roles = STRUCTURE_ROLES
    form_class = FanForm
    success_url = reverse_lazy("courses:fan_list")
    title = "Fanni tahrirlash"
    cancel_url = reverse_lazy("courses:fan_list")

    def get_queryset(self):
        return FanRepository().queryset()  # mavjud bo'lmasa — 404 (BUG-09)

    def form_valid(self, form):
        try:
            fan = FanService().update(self.object, form.cleaned_data)
        except DomainError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        messages.success(self.request, f"«{fan.nomi}» saqlandi.")
        return redirect(self.get_success_url())


class FanDeleteView(_ObjectActionView):
    allowed_roles = STRUCTURE_ROLES
    success_message = "«{nom}» fani o'chirildi."

    def get_object(self, pk):
        return get_object_or_404(FanRepository().queryset(), pk=pk)

    def perform(self, fan):
        FanService().delete(fan)

    def get_success_url(self, fan):
        return reverse("courses:fan_list")

    def describe(self, fan):
        return fan.nomi


# --- Guruhlar -------------------------------------------------------------------------------
class GuruhListView(RolePermissionMixin, HolatFilterMixin, PaginatedSearchMixin, ListView):
    """Ro'yxat: qidiruv (guruh, fan, o'qituvchi), holat, paginatsiya; so'rovlar soni doimiy."""

    template_name = "courses/guruh_list.html"
    context_object_name = "guruhlar"
    holat_choices = GURUH_HOLAT_CHOICES

    def get_queryset(self):
        repo = GuruhRepository()
        queryset = repo.filter_by_holat(repo.queryset(), self.get_holat())
        return repo.search(queryset, self.get_search_query())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_edit"] = has_role(self.request.user, STRUCTURE_ROLES)
        return context


class GuruhCreateView(FormPageMixin, RolePermissionMixin, FormView):
    allowed_roles = STRUCTURE_ROLES
    form_class = GuruhForm
    title = "Yangi guruh"
    cancel_url = reverse_lazy("courses:guruh_list")

    def form_valid(self, form):
        try:
            guruh = GuruhService().create(form.cleaned_data)
        except DomainError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        messages.success(
            self.request, f"«{guruh.nomi}» guruhi yaratildi. Endi o'quvchilarni qo'shing."
        )
        return redirect("courses:guruh_detail", pk=guruh.pk)


class GuruhUpdateView(FormPageMixin, RolePermissionMixin, UpdateView):
    allowed_roles = STRUCTURE_ROLES
    form_class = GuruhForm
    title = "Guruhni tahrirlash"
    cancel_url = reverse_lazy("courses:guruh_list")

    def get_queryset(self):
        return GuruhRepository().queryset()  # mavjud bo'lmasa — 404 (BUG-09)

    def form_valid(self, form):
        try:
            guruh = GuruhService().update(self.object, form.cleaned_data)
        except DomainError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        messages.success(self.request, f"«{guruh.nomi}» saqlandi.")
        return redirect("courses:guruh_detail", pk=guruh.pk)


class _GuruhHolatView(_ObjectActionView):
    """Guruhni arxivlash/tiklash (o'chirish yo'q): faqat POST."""

    allowed_roles = STRUCTURE_ROLES

    def get_object(self, pk):
        return get_object_or_404(GuruhRepository().queryset(), pk=pk)

    def get_success_url(self, guruh):
        return reverse("courses:guruh_list")

    def describe(self, guruh):
        return guruh.nomi


class GuruhArchiveView(_GuruhHolatView):
    success_message = "«{nom}» arxivga o'tkazildi."

    def perform(self, guruh):
        GuruhService().archive(guruh)


class GuruhRestoreView(_GuruhHolatView):
    success_message = "«{nom}» arxivdan qaytarildi."

    def perform(self, guruh):
        GuruhService().restore(guruh)


class GuruhDetailView(
    RolePermissionMixin, GuruhMixin, HolatFilterMixin, PaginatedSearchMixin, ListView
):
    """Guruh tafsiloti va uning a'zolari (yozilishlar): qidiruv, holat, paginatsiya."""

    template_name = "courses/guruh_detail.html"
    context_object_name = "yozilishlar"
    holat_choices = YOZILISH_HOLAT_CHOICES

    def get_queryset(self):
        repo = YozilishRepository()
        queryset = repo.for_guruh(repo.queryset(), self.guruh)
        queryset = repo.filter_by_holat(queryset, self.get_holat())
        return repo.search(queryset, self.get_search_query())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context["can_edit"] = has_role(user, STRUCTURE_ROLES)
        context["can_enroll"] = has_role(user, ENROLL_ROLES)
        context["can_discount"] = has_role(user, DISCOUNT_ROLES)
        return context


# --- Guruhdagi o'quvchilar ------------------------------------------------------------------
class GuruhOquvchilarView(RolePermissionMixin, GuruhMixin, PaginatedSearchMixin, ListView):
    """Guruhga qo'shish uchun faol o'quvchilar ro'yxati (qidiruv + paginatsiya).

    Guruhdagilar belgilanadi, lekin bu sahifa hech kimni OLIB TASHLAMAYDI (BIZ-07): faqat
    belgilanganlar alohida POST bilan qo'shiladi.
    """

    allowed_roles = ENROLL_ROLES
    template_name = "courses/guruh_oquvchilar.html"
    context_object_name = "oquvchilar"

    def get_queryset(self):
        repo = OquvchiRepository()
        queryset = repo.filter_by_holat(repo.queryset(), Oquvchi.Holat.FAOL)
        return repo.search(queryset, self.get_search_query())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["enrolled_ids"] = YozilishRepository().open_oquvchi_ids(self.guruh)  # PERF-01
        return context


class GuruhOquvchiQoshishView(RolePermissionMixin, View):
    """Belgilangan o'quvchilarni guruhga QO'SHADI. Guruhdagi boshqalarga tegmaydi."""

    allowed_roles = ENROLL_ROLES
    http_method_names = ["post"]

    def post(self, request, pk):
        guruh = get_object_or_404(GuruhRepository().queryset(), pk=pk)
        ids = parse_ids(request.POST.getlist("oquvchilar"))
        if not ids:
            messages.warning(request, "Hech kim belgilanmadi.")
            return redirect("courses:oquvchilar", pk=guruh.pk)
        try:
            result = YozilishService().enroll_many(guruh, ids)
        except DomainError as exc:
            messages.warning(request, str(exc))
            return redirect("courses:guruh_detail", pk=guruh.pk)
        if result.added:
            messages.success(request, f"{len(result.added)} ta o'quvchi guruhga qo'shildi.")
        for message in result.skipped:
            messages.warning(request, message)
        if result.not_found:
            messages.warning(request, f"{result.not_found} ta o'quvchi topilmadi.")
        return redirect("courses:guruh_detail", pk=guruh.pk)


class _YozilishActionView(_ObjectActionView):
    """Yozilish ustidagi amal; yozilish URL'dagi guruhga tegishli bo'lishi shart (aks holda 404)."""

    allowed_roles = ENROLL_ROLES

    def get_object(self, pk, yozilish_pk):
        return get_object_or_404(YozilishRepository().queryset(), pk=yozilish_pk, guruh_id=pk)

    def get_success_url(self, yozilish):
        return reverse("courses:guruh_detail", args=[yozilish.guruh_id])

    def describe(self, yozilish):
        return yozilish.oquvchi.full_name


class YozilishPauseView(_YozilishActionView):
    success_message = "{nom} yozilishi to'xtatildi."

    def perform(self, yozilish):
        YozilishService().pause(yozilish)


class YozilishResumeView(_YozilishActionView):
    success_message = "{nom} yozilishi davom ettirildi."

    def perform(self, yozilish):
        YozilishService().resume(yozilish)


class YozilishFinishView(_YozilishActionView):
    success_message = "{nom} guruhdan chiqarildi (yozilish tugatildi)."

    def perform(self, yozilish):
        YozilishService().finish(yozilish)


class YozilishDiscountView(_YozilishActionView):
    allowed_roles = DISCOUNT_ROLES
    success_message = "{nom} uchun chegirma saqlandi."

    def perform(self, yozilish):
        form = ChegirmaForm(self.request.POST)
        if not form.is_valid():
            raise DomainError(form.errors["chegirma"][0])
        YozilishService().set_discount(yozilish, form.cleaned_data["chegirma"])
