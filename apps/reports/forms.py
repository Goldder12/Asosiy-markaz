"""Hisobot filtri (GET): davr oralig'i. Yaroqsiz qiymat standart (oxirgi 12 oy) bilan."""

from django import forms

from apps.core.forms import BootstrapFormMixin, MonthInput, PeriodField
from apps.core.periods import Period

from .selectors import MAX_MONTHS, default_range, span


class ReportFilterForm(BootstrapFormMixin, forms.Form):
    dan = PeriodField(label="Boshlang'ich oy", required=False, widget=MonthInput())
    gacha = PeriodField(label="Oxirgi oy", required=False, widget=MonthInput())

    def clean(self):
        cleaned = super().clean()
        dan, gacha = cleaned.get("dan"), cleaned.get("gacha")
        if dan and gacha and gacha < dan:
            self.add_error("gacha", "Oxirgi oy boshlang'ich oydan oldin bo'lishi mumkin emas.")
        elif dan and gacha and span(dan, gacha) > MAX_MONTHS:
            self.add_error("gacha", f"Oraliq {MAX_MONTHS} oydan oshmasligi kerak.")
        return cleaned

    def resolved_range(self, today) -> tuple[Period, Period]:
        """Xatosiz bo'lsa — tanlangan oraliq; bo'sh maydon — standartdan; xato — to'liq standart."""
        default_dan, default_gacha = default_range(today)
        if self.errors:
            return default_dan, default_gacha
        dan = self.cleaned_data.get("dan")
        gacha = self.cleaned_data.get("gacha")
        if dan and not gacha:
            gacha = default_gacha if default_gacha >= dan else dan
        elif gacha and not dan:
            dan = gacha.shift(-(span(default_dan, default_gacha) - 1))
        if dan and gacha and (gacha < dan or span(dan, gacha) > MAX_MONTHS):
            return default_dan, default_gacha
        return dan or default_dan, gacha or default_gacha
