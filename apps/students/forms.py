from django import forms

from apps.core.forms import BootstrapFormMixin
from apps.core.validators import normalize_phone

from .models import Oquvchi

PHONE_PLACEHOLDER = "+998 90 123 45 67"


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
        return normalize_phone(self.cleaned_data["telefon"])

    def clean_ota_ona_telefon(self):
        value = self.cleaned_data.get("ota_ona_telefon")
        return normalize_phone(value) if value else None

    def clean_ota_onasi(self):
        return self.cleaned_data.get("ota_onasi") or None
