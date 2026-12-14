"""Formalar uchun umumiy mixin va maydonlar: Bootstrap sinflari, xato belgisi, oy (davr)."""

import re
from datetime import date

from django import forms
from django.core.exceptions import ValidationError

from .periods import Period

_MONTH_RE = re.compile(r"(\d{4})-(\d{1,2})")
MIN_YEAR, MAX_YEAR = 2000, 2100


class BootstrapFormMixin:
    """Barcha maydonlarga Bootstrap sinfini qo'shadi; xatoli maydonlarga `is-invalid`."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            css = "form-check-input" if isinstance(widget, forms.CheckboxInput) else "form-control"
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {css}".strip()

    def full_clean(self):
        super().full_clean()
        if self.is_bound:
            for name in self.errors:
                if name in self.fields:
                    attrs = self.fields[name].widget.attrs
                    attrs["class"] = f"{attrs.get('class', '')} is-invalid".strip()


class MonthInput(forms.TextInput):
    """Brauzerning oy tanlagichi (`<input type="month">`, qiymat: 2026-12)."""

    input_type = "month"


class PeriodField(forms.Field):
    """`YYYY-MM` → `Period`. Oy matn emas, qiymat obyekti (BIZ-10)."""

    widget = MonthInput
    default_error_messages = {
        "invalid": "Oyni YYYY-OO ko'rinishida kiriting (masalan, 2026-12).",
    }

    def to_python(self, value):
        if value in self.empty_values:
            return None
        if isinstance(value, Period):
            return value
        if isinstance(value, date):
            return Period.from_date(value)
        match = _MONTH_RE.fullmatch(str(value).strip())
        if match is None:
            raise ValidationError(self.error_messages["invalid"], code="invalid")
        yil, oy = int(match.group(1)), int(match.group(2))
        if not (1 <= oy <= 12 and MIN_YEAR <= yil <= MAX_YEAR):
            raise ValidationError(self.error_messages["invalid"], code="invalid")
        return Period(yil, oy)

    def prepare_value(self, value):
        if isinstance(value, Period):
            return f"{value.yil:04d}-{value.oy:02d}"
        if isinstance(value, date):
            return f"{value.year:04d}-{value.month:02d}"
        return value
