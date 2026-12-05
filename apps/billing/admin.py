"""Admin — FAQAT O'QISH. Pul yozuvlari admin orqali yaratilmaydi/o'zgartirilmaydi: bu ledger va
balansni buzadi (BIZ-03). Barcha o'zgarish `services/` orqali (to'lov, bekor qilish, maosh)."""

from django.contrib import admin

from .models import AuditJurnali, Chiqim, MaoshOperatsiyasi, Tolov


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Tolov)
class TolovAdmin(ReadOnlyAdmin):
    list_display = (
        "pk",
        "yozilish",
        "davr",
        "summa",
        "tolangan_vaqt",
        "qabul_qilgan",
        "bekor_qilingan",
    )
    list_filter = ("davr", "bekor_qilingan")
    list_select_related = ("yozilish__oquvchi", "yozilish__guruh", "qabul_qilgan")
    search_fields = (
        "yozilish__oquvchi__familiya",
        "yozilish__oquvchi__ism",
        "yozilish__guruh__nomi",
    )
    date_hierarchy = "tolangan_vaqt"


@admin.register(Chiqim)
class ChiqimAdmin(ReadOnlyAdmin):
    list_display = ("pk", "oqituvchi", "summa", "davr", "sana", "tolagan")
    list_select_related = ("oqituvchi", "tolagan")
    search_fields = ("oqituvchi__ism",)
    date_hierarchy = "sana"


@admin.register(MaoshOperatsiyasi)
class MaoshOperatsiyasiAdmin(ReadOnlyAdmin):
    list_display = ("pk", "oqituvchi", "turi", "summa", "davr", "created_at")
    list_filter = ("turi", "davr")
    list_select_related = ("oqituvchi",)
    search_fields = ("oqituvchi__ism",)


@admin.register(AuditJurnali)
class AuditJurnaliAdmin(ReadOnlyAdmin):
    list_display = ("vaqt", "foydalanuvchi", "amal", "obyekt_turi", "obyekt_id")
    list_filter = ("amal", "obyekt_turi")
    list_select_related = ("foydalanuvchi",)
