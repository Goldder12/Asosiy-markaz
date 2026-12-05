"""Shablonlar uchun umumiy filtrlar."""

from decimal import InvalidOperation

from django import template

from apps.core.money import format_som
from apps.core.periods import OY_NOMLARI
from apps.core.permissions import Role, user_role

register = template.Library()


@register.filter
def som(value):
    """250000 → '250 000 so'm'."""
    try:
        return format_som(value)
    except (InvalidOperation, TypeError, ValueError):
        return ""


@register.filter
def oy_nomi(value):
    """12 → 'Dekabr'."""
    try:
        oy = int(value)
    except (TypeError, ValueError):
        return ""
    return OY_NOMLARI[oy - 1] if 1 <= oy <= 12 else ""


@register.filter
def rol_nomi(user):
    role = user_role(user)
    if not role:
        return "Rolsiz"
    return dict(Role.choices).get(role, role)


@register.simple_tag(takes_context=True)
def nav_active(context, namespace):
    """Joriy URL shu namespace'ga tegishli bo'lsa 'active' qaytaradi."""
    match = getattr(context.get("request"), "resolver_match", None)
    return "active" if match and match.namespace == namespace else ""
