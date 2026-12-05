from decimal import Decimal

from django import forms

from apps.core.forms import BootstrapFormMixin
from apps.core.validators import normalize_phone

from .models import Oqituvchi


class OqituvchiForm(BootstrapFormMixin, forms.ModelForm):
    """`maosh` yo'q (BIZ-03). Bo'sh `foiz` — 0 (BUG-03); 0–100 dan tashqarisi rad etiladi."""

    class Meta:
        model = Oqituvchi
        fields = ["ism", "telefon", "foiz"]
        widgets = {
            "telefon": forms.TextInput(attrs={"type": "tel", "placeholder": "+998 90 123 45 67"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["foiz"].required = False
        self.fields["foiz"].help_text = "0 dan 100 gacha. Bo'sh qoldirilsa — 0."

    def clean_telefon(self):
        return normalize_phone(self.cleaned_data["telefon"])

    def clean_foiz(self):
        value = self.cleaned_data.get("foiz")
        return Decimal(0) if value is None else value
