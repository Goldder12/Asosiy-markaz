"""Formalar faqat kiruvchi ma'lumotni tekshiradi; biznes qoidalar — `services/` da."""

from django import forms

from apps.core.forms import BootstrapFormMixin, MonthInput, PeriodField
from apps.core.periods import Period
from apps.courses.repositories import GuruhRepository

from .repositories import BEKOR, FAOL, HAMMASI


class _SummaDavrIzohForm(BootstrapFormMixin, forms.Form):
    davr = PeriodField(label="Qaysi oy uchun", initial=Period.today)
    summa = forms.DecimalField(
        label="Summa (so'm)",
        min_value=1,
        max_digits=12,
        decimal_places=0,
        widget=forms.NumberInput(attrs={"min": 1, "step": 1}),
    )
    izoh = forms.CharField(label="Izoh", required=False, max_length=255)


class TolovForm(_SummaDavrIzohForm):
    """To'lov qabul qilish. Yozilish URL'dan olinadi (o'quvchi va guruh shu orqali aniq)."""


class ChiqimForm(_SummaDavrIzohForm):
    """Maosh to'lash (chiqim)."""

    davr = PeriodField(label="Qaysi oy maoshi uchun", initial=Period.today)


class BekorForm(BootstrapFormMixin, forms.Form):
    sabab = forms.CharField(
        label="Bekor qilish sababi",
        max_length=255,
        widget=forms.Textarea(attrs={"rows": 2}),
        error_messages={"required": "Bekor qilish sababini kiriting."},
    )


HOLAT_CHOICES = ((FAOL, "Amaldagi"), (BEKOR, "Bekor qilingan"), (HAMMASI, "Hammasi"))


class _GuruhFilterMixin:
    def _setup_guruh(self):
        self.fields["guruh"].queryset = GuruhRepository().queryset()
        self.fields["guruh"].empty_label = "Barcha guruhlar"


class TolovFilterForm(_GuruhFilterMixin, BootstrapFormMixin, forms.Form):
    """Ro'yxat filtri (GET). Yaroqsiz qiymat shunchaki e'tiborga olinmaydi."""

    davr = PeriodField(label="Oy", required=False, widget=MonthInput())
    dan = forms.DateField(
        label="Dan", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    gacha = forms.DateField(
        label="Gacha", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    guruh = forms.ModelChoiceField(label="Guruh", queryset=None, required=False)
    holat = forms.ChoiceField(label="Holat", choices=HOLAT_CHOICES, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._setup_guruh()


class QarzFilterForm(_GuruhFilterMixin, BootstrapFormMixin, forms.Form):
    davr = PeriodField(label="Oy", required=False, widget=MonthInput())
    guruh = forms.ModelChoiceField(label="Guruh", queryset=None, required=False)
    hammasi = forms.BooleanField(label="Qarzi yo'qlarni ham ko'rsatish", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._setup_guruh()
