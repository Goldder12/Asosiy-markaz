"""Boshqa ilovalar shablonlari uchun: billing ruxsatlari (rollar bitta joyda — permissions.py)."""

from django import template

from apps.core.permissions import has_role

from ..permissions import PAYMENT_ROLES, VIEW_ROLES

register = template.Library()


@register.filter
def can_pay(user):
    """Foydalanuvchi to'lov qabul qila oladimi."""
    return has_role(user, PAYMENT_ROLES)


@register.filter
def can_view_billing(user):
    """Moliya bo'limini (to'lovlar, qarzdorlik, maosh) ko'ra oladimi."""
    return has_role(user, VIEW_ROLES)
