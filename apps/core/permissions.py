"""Rollar va ruxsatlar (SEC-03)."""

from __future__ import annotations

from django.contrib.auth.mixins import AccessMixin
from django.core.exceptions import PermissionDenied
from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Administrator"
    KASSIR = "kassir", "Kassir"
    KUZATUVCHI = "kuzatuvchi", "Kuzatuvchi"


ALL_ROLES: tuple[str, ...] = tuple(Role.values)


def user_role(user) -> str | None:
    """Foydalanuvchi roli; kirmagan yoki rolsiz bo'lsa None. Superuser — admin."""
    if not getattr(user, "is_authenticated", False):
        return None
    if user.is_superuser:
        return Role.ADMIN
    profile = getattr(user, "profile", None)  # profil yo'q bo'lsa ham xato bermaydi
    return (profile.role or None) if profile is not None else None


def has_role(user, roles) -> bool:
    role = user_role(user)
    return role is not None and role in roles


class RolePermissionMixin(AccessMixin):
    """View'ga rol bo'yicha kirishni cheklaydi.

    - kirmagan foydalanuvchi → login sahifasiga (`next` bilan);
    - kirgan, lekin roli yo'q yoki ruxsat etilmagan → 403.

    Foydalanish: `allowed_roles = ("admin", "kassir")`. Standart — barcha rollar
    (rolsiz foydalanuvchi baribir kira olmaydi).
    """

    allowed_roles: tuple[str, ...] = ALL_ROLES
    permission_denied_message = "Bu sahifaga kirish uchun sizda ruxsat yo'q."

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not has_role(request.user, self.allowed_roles):
            raise PermissionDenied(self.get_permission_denied_message())
        return super().dispatch(request, *args, **kwargs)
