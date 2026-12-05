"""Billing view'lari — faqat HTTP: forma → servis → javob. Biznes qoida `services/` da."""

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.utils.functional import cached_property
from django.views import View
from django.views.generic import DetailView, FormView, ListView

from apps.core.exceptions import DomainError
from apps.core.forms import PeriodField
from apps.core.money import format_som
from apps.core.pagination import PaginatedSearchMixin
from apps.core.periods import Period
from apps.core.permissions import RolePermissionMixin, has_role
from apps.teachers.repositories import ARXIV, OqituvchiRepository
from apps.teachers.repositories import FAOL as TEACHER_FAOL
from apps.teachers.repositories import HAMMASI as TEACHER_HAMMASI

from .container import debt_service, ledger_service, payment_service, payout_service
from .forms import BekorForm, ChiqimForm, QarzFilterForm, TolovFilterForm, TolovForm
from .permissions import CANCEL_ROLES, PAYMENT_ROLES, PAYOUT_ROLES, VIEW_ROLES
from .repositories import FAOL, LedgerRepository, TolovRepository

OPERATSIYALAR_LIMIT = 50
TEACHER_HOLAT_CHOICES = ((TEACHER_FAOL, "Faol"), (ARXIV, "Arxivda"), (TEACHER_HAMMASI, "Hammasi"))


# --- To'lovlar ------------------------------------------------------------------------------
class TolovRoyxatiView(RolePermissionMixin, PaginatedSearchMixin, ListView):
    """To'lovlar tarixi: qidiruv (familiya/ism/telefon), oy, sana oralig'i, guruh, holat."""

    allowed_roles = VIEW_ROLES
    template_name = "billing/tolov_royxati.html"
    context_object_name = "tolovlar"

    @cached_property
    def filter_form(self) -> TolovFilterForm:
        form = TolovFilterForm(self.request.GET)
        form.is_valid()  # yaroqsiz maydonlar `cleaned_data` ga tushmaydi — e'tiborga olinmaydi
        return form

    def get_queryset(self):
        repo = TolovRepository()
        data = self.filter_form.cleaned_data
        queryset = repo.filter_by_holat(repo.queryset(), data.get("holat") or FAOL)
        if data.get("davr"):
            queryset = repo.filter_by_davr(queryset, data["davr"].first_day())
        if data.get("guruh"):
            queryset = repo.filter_by_guruh(queryset, data["guruh"].pk)
        queryset = repo.between(queryset, data.get("dan"), data.get("gacha"))  # BUG-10
        return repo.search(queryset, self.get_search_query())  # BUG-02

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        context["jami"] = TolovRepository().total(self.object_list)
        context["can_cancel"] = has_role(self.request.user, CANCEL_ROLES)
        return context


class TolovQabulView(RolePermissionMixin, FormView):
    """Bitta yozilish (o'quvchi + guruh) uchun to'lov qabul qilish."""

    allowed_roles = PAYMENT_ROLES
    form_class = TolovForm
    template_name = "billing/tolov_qabul.html"

    @cached_property
    def yozilish(self):
        yozilish = TolovRepository().get_yozilish(self.kwargs["yozilish_pk"])
        if yozilish is None:
            raise Http404("Yozilish topilmadi.")
        return yozilish

    def get_initial(self):
        davr = Period.today()
        try:  # qarzdorlik sahifasidan: ?davr=2026-11
            davr = PeriodField().clean(self.request.GET.get("davr")) or davr
        except ValidationError:
            pass
        return {"summa": self.yozilish.chegirmali_narx, "davr": davr}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        repo = TolovRepository()
        context["yozilish"] = self.yozilish
        context["kutilgan"] = self.yozilish.chegirmali_narx
        context["qabul_mumkin"] = self.yozilish.holat == "faol"
        context["tolovlar"] = repo.for_yozilish(repo.queryset(), self.yozilish).order_by(
            "-davr", "-pk"
        )[:24]
        return context

    def form_valid(self, form):
        data = form.cleaned_data
        try:
            tolov = payment_service().accept(
                yozilish=self.yozilish,
                davr=data["davr"],
                summa=data["summa"],
                izoh=data["izoh"],
                qabul_qilgan=self.request.user,
            )
        except DomainError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)  # to'liq kontekst bilan qayta chizadi (BUG-11)
        messages.success(self.request, f"To'lov qabul qilindi: {format_som(tolov.summa)}.")
        qarz = self.yozilish.chegirmali_narx - tolov.summa
        if qarz > 0:
            messages.warning(
                self.request, f"Qisman to'lov: shu oy uchun {format_som(qarz)} qarz qoldi."
            )
        return redirect("billing:chek", uuid=tolov.uuid)


class TolovBekorView(RolePermissionMixin, View):
    """To'lovni bekor qilish: faqat POST (+ CSRF), sabab majburiy. Tahrir o'rniga."""

    allowed_roles = CANCEL_ROLES
    http_method_names = ["post"]

    def post(self, request, pk):
        tolov = get_object_or_404(TolovRepository().queryset(), pk=pk)
        form = BekorForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Bekor qilish sababini kiriting.")
            return redirect("billing:list")
        try:
            payment_service().cancel(
                tolov, sabab=form.cleaned_data["sabab"], bekor_qilgan=request.user
            )
        except DomainError as exc:
            messages.warning(request, str(exc))
        else:
            messages.success(
                request,
                "To'lov bekor qilindi. Xato bo'lsa, to'g'ri summa bilan qaytadan qabul qiling.",
            )
        return redirect("billing:list")


class TolovChekView(RolePermissionMixin, DetailView):
    """Chek: ketma-ket ID emas, UUID bo'yicha (SEC-09) va faqat ruxsatli rollarga."""

    allowed_roles = VIEW_ROLES
    template_name = "billing/chek.html"
    context_object_name = "tolov"
    slug_field = "uuid"
    slug_url_kwarg = "uuid"

    def get_queryset(self):
        return TolovRepository().queryset()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["markaz"] = settings.MARKAZ
        return context


class QarzdorlikView(RolePermissionMixin, PaginatedSearchMixin, ListView):
    """Qarzdorlik: faol yozilish × tanlangan oy − amaldagi to'lovlar (chegirma hisobga olinadi)."""

    allowed_roles = VIEW_ROLES
    template_name = "billing/qarzdorlik.html"
    context_object_name = "qatorlar"

    @cached_property
    def filter_form(self) -> QarzFilterForm:
        form = QarzFilterForm(self.request.GET)
        form.is_valid()
        return form

    @cached_property
    def davr(self) -> Period:
        return self.filter_form.cleaned_data.get("davr") or Period.today()

    def get_queryset(self):
        data = self.filter_form.cleaned_data
        self.report = debt_service().report(
            self.davr,
            guruh_id=data["guruh"].pk if data.get("guruh") else None,
            query=self.get_search_query(),
            faqat_qarzdor=not data.get("hammasi"),
        )
        return self.report.rows

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        context["davr"] = self.davr
        context["report"] = self.report
        context["can_pay"] = has_role(self.request.user, PAYMENT_ROLES)
        return context


# --- Maosh ----------------------------------------------------------------------------------
class MaoshRoyxatiView(RolePermissionMixin, PaginatedSearchMixin, ListView):
    """O'qituvchilar va ularning maosh balansi (ledger yig'indisi) — bitta so'rovda."""

    allowed_roles = VIEW_ROLES
    template_name = "billing/maosh_royxati.html"
    context_object_name = "oqituvchilar"

    def get_holat(self) -> str:
        value = self.request.GET.get("holat", TEACHER_FAOL)
        return value if value in {choice for choice, _ in TEACHER_HOLAT_CHOICES} else TEACHER_FAOL

    def get_queryset(self):
        repo = OqituvchiRepository()
        queryset = repo.filter_by_holat(repo.queryset(), self.get_holat())
        queryset = repo.search(queryset, self.get_search_query())
        return LedgerRepository().with_balances(queryset)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["holat"] = self.get_holat()
        context["holat_choices"] = TEACHER_HOLAT_CHOICES
        return context


class MaoshView(RolePermissionMixin, FormView):
    """O'qituvchi maosh sahifasi: hisoblangan / to'langan / qoldiq va maosh to'lash formasi."""

    allowed_roles = PAYOUT_ROLES
    form_class = ChiqimForm
    template_name = "billing/maosh.html"

    @cached_property
    def oqituvchi(self):
        return get_object_or_404(OqituvchiRepository().queryset(), pk=self.kwargs["oqituvchi_pk"])

    def get_context_data(self, **kwargs):
        # Xatoda ham (form_invalid) sahifa to'liq kontekst bilan chiziladi (BUG-11).
        context = super().get_context_data(**kwargs)
        ledger = LedgerRepository()
        context["oqituvchi"] = self.oqituvchi
        context["jami"] = ledger.totals(self.oqituvchi)
        context["oylar"] = ledger.monthly(self.oqituvchi)
        context["operatsiyalar"] = ledger.queryset_for(self.oqituvchi)[:OPERATSIYALAR_LIMIT]
        context["operatsiyalar_limit"] = OPERATSIYALAR_LIMIT
        return context

    def form_valid(self, form):
        data = form.cleaned_data
        try:
            chiqim = payout_service().pay(
                oqituvchi=self.oqituvchi,
                summa=data["summa"],
                davr=data["davr"],
                izoh=data["izoh"],
                tolagan=self.request.user,
            )
        except DomainError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        balans = ledger_service().balance(self.oqituvchi)
        messages.success(
            self.request,
            f"{format_som(chiqim.summa)} maosh to'landi. Qoldiq: {format_som(balans)}.",
        )
        return redirect("billing:payout", oqituvchi_pk=self.oqituvchi.pk)
