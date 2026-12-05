from django import forms
from .models import Oquvchi

class OquvchiForm(forms.ModelForm):
    class Meta:
        model = Oquvchi
        fields = ['ism', 'familiya', 'manzil', 'maktab', 'telefon', 'ota_onasi', 'ota_ona_telefon','oylik_tulov']