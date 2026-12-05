from django.contrib import admin

from .models import Oquvchi


@admin.register(Oquvchi)
class OquvchiAdmin(admin.ModelAdmin):
    list_display = ("familiya", "ism", "telefon", "maktab", "holat")
    list_filter = ("holat",)
    search_fields = ("ism", "familiya", "telefon")
    ordering = ("familiya", "ism")
