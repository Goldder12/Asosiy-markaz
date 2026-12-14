"""Shablonlar uchun umumiy filtrlar."""

from decimal import InvalidOperation

from django import template

from apps.core.money import format_som
from apps.core.periods import OY_NOMLARI
from apps.core.permissions import Role, has_role, user_role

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


@register.filter
def role_in(user, roles: str) -> bool:
    """`{% if user|role_in:"admin,kassir" %}` — havolani ko'rsatish (ruxsat `has_role` da)."""
    return has_role(user, [r.strip() for r in roles.split(",") if r.strip()])


@register.simple_tag(takes_context=True)
def nav_active(context, namespace):
    """Joriy URL shu namespace'ga tegishli bo'lsa 'active' qaytaradi."""
    match = getattr(context.get("request"), "resolver_match", None)
    return "active" if match and match.namespace == namespace else ""


# Topbar sarlavhasi: joriy sahifa bo'limi (faqat ko'rinish uchun).
_SECTION_TITLES = {
    ("core", "home"): "Bosh sahifa",
    ("reports", None): "Hisobotlar",
    ("students", None): "O'quvchilar",
    ("teachers", None): "O'qituvchilar",
    ("exchange", None): "Import / Eksport",
    ("courses", "fan_list"): "Fanlar",
    ("courses", "fan_create"): "Yangi fan",
    ("courses", "fan_update"): "Fan ma'lumotlari",
    ("courses", "guruh_list"): "Guruhlar",
    ("courses", "guruh_create"): "Yangi guruh",
    ("courses", "guruh_detail"): "Guruh ma'lumotlari",
    ("courses", "guruh_update"): "Guruh ma'lumotlari",
    ("courses", "oquvchilar"): "Guruhga o'quvchi qo'shish",
    ("billing", "qarzdorlik"): "Qarzdorlik",
    ("billing", "qabul"): "To'lov qabul qilish",
    ("billing", "chek"): "To'lov cheki",
    ("billing", "maosh_list"): "O'qituvchilar maoshi",
    ("billing", "payout"): "Maosh to'lash",
    ("billing", "list"): "To'lovlar",
    ("accounts", "login"): "Kirish",
}


@register.simple_tag(takes_context=True)
def section_title(context) -> str:
    """Topbar uchun joriy sahifa nomi (bo'lmasa — brend nomi)."""
    match = getattr(context.get("request"), "resolver_match", None)
    if match is None:
        return "Asosiy markaz"
    return _SECTION_TITLES.get(
        (match.namespace, match.url_name),
        _SECTION_TITLES.get((match.namespace, None), "Asosiy markaz"),
    )
