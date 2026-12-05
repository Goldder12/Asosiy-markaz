"""Formalar faqat kiruvchi ma'lumotni tekshiradi."""

from django import forms

from apps.core.forms import MonthInput, PeriodField

from . import registry

# nom → (yorliq, <input type>) — sahifa va forma bir xil ro'yxatdan foydalanadi
FILTERS = {
    "dan": ("Dan (sana)", "date"),
    "gacha": ("Gacha (sana)", "date"),
    "davr": ("Oy", "month"),
    "dan_oy": ("Boshlang'ich oy", "month"),
    "gacha_oy": ("Oxirgi oy", "month"),
    "q": ("Qidiruv (ism, familiya, telefon)", "search"),
}


class UploadForm(forms.Form):
    file = forms.FileField(
        label="Fayl (.xlsx yoki .csv)",
        error_messages={"required": "Fayl tanlanmagan. Iltimos, faylni yuklang."},
    )


class ExportFilterForm(forms.Form):
    """Eksport so'rovi (GET). Qaysi filtr qo'llanishini dataset (`filter_fields`) belgilaydi."""

    format = forms.ChoiceField(required=False)
    dan = forms.DateField(required=False)
    gacha = forms.DateField(required=False)
    davr = PeriodField(required=False, widget=MonthInput())
    dan_oy = PeriodField(required=False, widget=MonthInput())
    gacha_oy = PeriodField(required=False, widget=MonthInput())
    q = forms.CharField(required=False, max_length=100)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["format"].choices = [(name, name) for name in registry.formats.names()]

    def clean(self):
        cleaned = super().clean()
        dan, gacha = cleaned.get("dan"), cleaned.get("gacha")
        if dan and gacha and gacha < dan:
            self.add_error("gacha", "«Gacha» sanasi «Dan» dan oldin bo'lishi mumkin emas.")
        dan_oy, gacha_oy = cleaned.get("dan_oy"), cleaned.get("gacha_oy")
        if dan_oy and gacha_oy and gacha_oy < dan_oy:
            self.add_error("gacha_oy", "Oxirgi oy boshlang'ich oydan oldin bo'lishi mumkin emas.")
        return cleaned
