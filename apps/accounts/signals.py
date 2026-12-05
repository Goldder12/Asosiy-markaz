from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.core.permissions import Role

from .models import Profile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, raw=False, **kwargs):
    """Har bir yangi foydalanuvchiga profil: superuser — admin, qolganlar — rolsiz."""
    if raw or not created:
        return
    Profile.objects.get_or_create(
        user=instance,
        defaults={"role": Role.ADMIN if instance.is_superuser else ""},
    )
