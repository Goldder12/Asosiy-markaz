from django.contrib import admin

from .models import Fan, Guruh, Yozilish


@admin.register(Fan)
class FanAdmin(admin.ModelAdmin):
    list_display = ("nomi",)
    search_fields = ("nomi",)
    ordering = ("nomi",)


@admin.register(Guruh)
class GuruhAdmin(admin.ModelAdmin):
    list_display = ("nomi", "fan", "oqituvchi", "daraja", "narx", "kutish", "faol")
    list_filter = ("faol", "kutish", "daraja", "fan")
    list_select_related = ("fan", "oqituvchi")
    search_fields = ("nomi", "fan__nomi", "oqituvchi__ism")
    ordering = ("nomi",)


@admin.register(Yozilish)
class YozilishAdmin(admin.ModelAdmin):
    list_display = ("oquvchi", "guruh", "holat", "boshlangan", "tugagan", "chegirma")
    list_filter = ("holat", "guruh")
    list_select_related = ("oquvchi", "guruh")
    search_fields = ("oquvchi__ism", "oquvchi__familiya", "guruh__nomi")
    autocomplete_fields = ("oquvchi", "guruh")
