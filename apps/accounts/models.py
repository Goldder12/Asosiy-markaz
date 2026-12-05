from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel
from apps.core.permissions import Role


class Profile(TimeStampedModel):
    """Foydalanuvchi roli. Bo'sh rol — tizimga kirsa ham himoyalangan sahifalarga kira olmaydi."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="Foydalanuvchi",
    )
    role = models.CharField("Rol", max_length=20, choices=Role.choices, blank=True, default="")

    class Meta:
        verbose_name = "Profil"
        verbose_name_plural = "Profillar"

    def __str__(self):
        return f"{self.user} — {self.get_role_display() or 'rolsiz'}"
