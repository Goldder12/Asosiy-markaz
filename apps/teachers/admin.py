from django.contrib import admin

from .models import Oqituvchi


@admin.register(Oqituvchi)
class OqituvchiAdmin(admin.ModelAdmin):
    list_display = ("ism", "telefon", "foiz", "faol")
    list_filter = ("faol",)
    search_fields = ("ism", "telefon")
    ordering = ("ism",)
