from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError

from apps.core.forms import BootstrapFormMixin
from apps.core.validators import PHONE_ERROR, normalize_phone, validate_percent

from .models import Oqituvchi


class FoizField(forms.DecimalField):
    """Bo'sh yoki faqat bo'sh joydan iborat qiymat — `None` (BUG-03: keyin 0 bo'ladi)."""

    def to_python(self, value):
        if isinstance(value, str):
            value = value.strip()
        return super().to_python(value)


class OqituvchiForm(BootstrapFormMixin, forms.ModelForm):
    """`maosh` yo'q (BIZ-03). Bo'sh `foiz` — 0 (BUG-03); 0–100 dan tashqarisi rad etiladi."""

    foiz = FoizField(
        label="Foiz",
        max_digits=5,
        decimal_places=2,
        required=False,
        validators=[validate_percent],
        help_text="0 dan 100 gacha. Bo'sh qoldirilsa — 0.",
    )

    class Meta:
        model = Oqituvchi
        fields = ["ism", "telefon", "foiz"]
        widgets = {
            "telefon": forms.TextInput(attrs={"type": "tel", "placeholder": "+998 90 123 45 67"}),
        }

    def clean_telefon(self):
        phone = normalize_phone(self.cleaned_data["telefon"])
        if phone is None:
            raise ValidationError(PHONE_ERROR, code="invalid_phone")
        return phone

    def clean_foiz(self):
        value = self.cleaned_data.get("foiz")
        return Decimal(0) if value is None else value
