from django import forms

from apps.core.forms import BootstrapFormMixin

from .models import Fan, Guruh
from .repositories import FanRepository, GuruhRepository


class FanForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Fan
        fields = ["nomi"]


class GuruhForm(BootstrapFormMixin, forms.ModelForm):
    """Fan va o'qituvchi majburiy (BIZ-05, BIZ-08). `faol` yo'q — arxivlash alohida amal."""

    class Meta:
        model = Guruh
        fields = ["nomi", "fan", "oqituvchi", "daraja", "narx", "kutish"]
        widgets = {
            "narx": forms.NumberInput(attrs={"min": 0}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Arxivdagi o'qituvchi tanlanmaydi; faqat guruhning hozirgi o'qituvchisi (arxivda
        # bo'lsa ham) ro'yxatda qoladi — shunda boshqa maydonni tahrirlash to'sqinlik qilmaydi.
        current_pk = self.instance.oqituvchi_id if self.instance.pk else None
        self.fields["fan"].queryset = FanRepository().queryset()
        self.fields["fan"].empty_label = "— fanni tanlang —"
        self.fields["oqituvchi"].queryset = GuruhRepository().assignable_oqituvchilar(current_pk)
        self.fields["oqituvchi"].empty_label = "— o'qituvchini tanlang —"


class ChegirmaForm(forms.Form):
    """Yozilish chegirmasi: 0 dan 100 foizgacha."""

    chegirma = forms.DecimalField(
        label="Chegirma (%)", min_value=0, max_value=100, max_digits=5, decimal_places=2
    )
