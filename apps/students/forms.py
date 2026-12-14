from django import forms
from django.core.exceptions import ValidationError

from apps.core.forms import BootstrapFormMixin
from apps.core.validators import PHONE_ERROR, normalize_phone

from .models import Oquvchi

PHONE_PLACEHOLDER = "+998 90 123 45 67"


def _cleaned_phone(value: str) -> str:
    """Telefonni `+998XXXXXXXXX` ga keltiradi; yaroqsiz bo'lsa xato beradi."""
    phone = normalize_phone(value)
    if phone is None:
        raise ValidationError(PHONE_ERROR, code="invalid_phone")
    return phone


class OquvchiForm(BootstrapFormMixin, forms.ModelForm):
    """Yagona forma: validatsiya shu yerda (BUG-06). Telefon `+998XXXXXXXXX` ga keltiriladi."""

    class Meta:
        model = Oquvchi
        fields = ["ism", "familiya", "maktab", "manzil", "telefon", "ota_onasi", "ota_ona_telefon"]
        widgets = {
            "manzil": forms.Textarea(attrs={"rows": 2}),
            "telefon": forms.TextInput(attrs={"type": "tel", "placeholder": PHONE_PLACEHOLDER}),
            "ota_ona_telefon": forms.TextInput(
                attrs={"type": "tel", "placeholder": PHONE_PLACEHOLDER}
            ),
        }

    def clean_telefon(self):
        return _cleaned_phone(self.cleaned_data["telefon"])

    def clean_ota_ona_telefon(self):
        value = self.cleaned_data.get("ota_ona_telefon")
        return _cleaned_phone(value) if value else None

    def clean_ota_onasi(self):
        return self.cleaned_data.get("ota_onasi") or None
