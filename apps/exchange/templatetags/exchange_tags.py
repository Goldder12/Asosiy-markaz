"""Navbar uchun: foydalanuvchi import/eksport bo'limidan foydalana oladimi (rollar registrdan)."""

from django import template

from apps.core.permissions import has_role

from .. import registry

register = template.Library()


@register.filter
def can_use_exchange(user):
    classes = [cls for _, cls in registry.datasets.items()]
    classes += [cls for _, cls in registry.importers.items()]
    return any(has_role(user, cls.allowed_roles) for cls in classes)
