"""Shablonlar uchun umumiy filtrlar."""

import re
from decimal import InvalidOperation
from functools import lru_cache
from pathlib import Path

from django import template
from django.conf import settings
from django.utils.safestring import mark_safe

from apps.core.money import format_som
from apps.core.periods import OY_NOMLARI
from apps.core.permissions import Role, has_role, user_role

register = template.Library()

# Lucide (ISC) ikonkalari — lokal SVG fayllar (`static/vendor/lucide/icons/`).
ICON_DIR = Path(settings.BASE_DIR) / "static" / "vendor" / "lucide" / "icons"
_ICON_NAME = re.compile(r"[a-z0-9-]+")
_ICON_INNER = re.compile(r"<svg[^>]*>(.*)</svg>", re.S)


@lru_cache(maxsize=256)
def _icon_inner(name: str) -> str | None:
    if not _ICON_NAME.fullmatch(name):
        return None
    path = ICON_DIR / f"{name}.svg"
    if not path.is_file():
        return None
    match = _ICON_INNER.search(path.read_text(encoding="utf-8"))
    return match.group(1).strip() if match else None


@register.simple_tag
def icon(name: str, extra: str = "") -> str:
    """`{% icon "users" "mr-1" %}` — chiziqli (Lucide) SVG ikonka, rangni `currentColor` oladi."""
    inner = _icon_inner(name)
    if inner is None:
        return ""
    classes = f"icon icon-{name} {extra}".strip()
    return mark_safe(
        f'<svg class="{classes}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
        f'focusable="false">{inner}</svg>'
    )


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


@register.simple_tag(takes_context=True)
def nav_active_urls(context, namespace, url_names):
    """Joriy URL aynan shu namespace va url_name'lardan biri bo'lsa 'active'."""
    match = getattr(context.get("request"), "resolver_match", None)
    if not match or match.namespace != namespace:
        return ""
    names = [name.strip() for name in url_names.split(",") if name.strip()]
    return "active" if match.url_name in names else ""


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
