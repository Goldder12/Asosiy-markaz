from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from apps.core.permissions import user_role

from .models import Profile

User = get_user_model()


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    verbose_name_plural = "Rol"


class UserAdmin(BaseUserAdmin):
    inlines = [ProfileInline]
    list_display = (*BaseUserAdmin.list_display, "rol")

    @admin.display(description="Rol")
    def rol(self, obj):
        return user_role(obj) or "—"

    def get_inline_instances(self, request, obj=None):
        # Yangi foydalanuvchi qo'shishda profil signal orqali yaratiladi;
        # inline ham yaratsa, takroriy (OneToOne) xato bo'lardi.
        if obj is None:
            return []
        return super().get_inline_instances(request, obj)


admin.site.unregister(User)
admin.site.register(User, UserAdmin)
